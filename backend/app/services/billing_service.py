"""Billing and subscription helpers using Plan/Subscription/Payment ORM models."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

import httpx
import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.branding import PRODUCT_NAME
from app.config import settings
from app.models.organization import Organization
from app.models.payment import Payment
from app.models.plan import Plan
from app.models.subscription import Subscription

FREE_PLAN_CODE = "free"
LEGACY_ENTERPRISE_PLAN_CODE = "enterprise_manual"
PAID_PLAN_CODES = ("go", "plus", "pro")
SUPPORTED_PAYMENT_METHODS = {"upi", "card"}
PLAN_RANK = {
    FREE_PLAN_CODE: 0,
    "go": 1,
    "plus": 2,
    "pro": 3,
    LEGACY_ENTERPRISE_PLAN_CODE: 4,
}

PLAN_DISPLAY_META: dict[str, dict[str, Any]] = {
    "free": {
        "description": (f"Self-serve evaluation tier for trying {PRODUCT_NAME} before upgrade."),
        "badge": "Trial",
    },
    "go": {
        "description": ("Small-team production access with a lightweight monthly subscription."),
        "badge": "Starter",
    },
    "plus": {
        "description": ("Growing-team plan with room for more apps, users, and admin operations."),
        "badge": "Popular",
    },
    "pro": {
        "description": (
            "Full-access plan for unrestricted production demos and larger organizations."
        ),
        "badge": "Full Access",
    },
    LEGACY_ENTERPRISE_PLAN_CODE: {
        "description": ("Legacy enterprise access provisioned manually by the platform."),
        "badge": "Legacy",
        "hidden": True,
    },
}

CHECKOUT_TTL_SECONDS = 1200  # 20 minutes


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _payment_provider() -> str:
    provider = str(settings.PAYMENTS_PROVIDER or "demo").strip().lower()
    return provider if provider in {"demo", "razorpay"} else "demo"


def _plan_rank(plan_code: str | None) -> int:
    normalized = str(plan_code or "").strip().lower()
    return PLAN_RANK.get(normalized, 0)


# ── Plan helpers ────────────────────────────────────────────────────


async def get_plan_by_code(db: AsyncSession, code: str) -> Optional[Plan]:
    result = await db.execute(select(Plan).where(Plan.name == code.strip().lower()))
    return result.scalar_one_or_none()


def serialize_plan_row(plan: Plan) -> dict[str, Any]:
    meta = PLAN_DISPLAY_META.get(plan.name, {})
    cycle_days = settings.SUBSCRIPTION_CYCLE_DAYS
    price = plan.price_monthly_cents
    return {
        "code": plan.name,
        "name": plan.display_name,
        "badge": meta.get("badge"),
        "description": meta.get("description", ""),
        "price_paise": price,
        "price_inr": price / 100,
        "price_display": ("Free" if price == 0 else f"Rs {price / 100:.0f}"),
        "currency": plan.currency,
        "cycle_days": cycle_days,
        "interval_label": f"Every {cycle_days} days",
        "limits": {
            k: v
            for k, v in {
                "max_users": plan.max_users,
                "max_apps": plan.max_applications,
            }.items()
            if v is not None
        },
        "features": list(plan.features or []),
        "hidden": bool(meta.get("hidden", not plan.is_public)),
    }


async def get_visible_plan_catalog(
    db: AsyncSession,
) -> list[dict[str, Any]]:
    result = await db.execute(
        select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.price_monthly_cents.asc())
    )
    return [serialize_plan_row(p) for p in result.scalars().all()]


# ── Subscription helpers ────────────────────────────────────────────


async def get_org_subscription(db: AsyncSession, org_id: UUID) -> Optional[Subscription]:
    result = await db.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan))
        .where(Subscription.org_id == org_id)
    )
    return result.scalar_one_or_none()


def serialize_subscription(sub: Subscription) -> dict[str, Any]:
    plan = sub.plan
    return {
        "plan_code": plan.name if plan else None,
        "plan_name": plan.display_name if plan else None,
        "status": sub.status,
        "managed_manually": sub.payment_provider is None,
        "cancel_at_period_end": sub.cancel_at_period_end,
        "current_period_start": (
            sub.current_period_start.isoformat() if sub.current_period_start else None
        ),
        "current_period_end": (
            sub.current_period_end.isoformat() if sub.current_period_end else None
        ),
    }


async def get_org_payments(db: AsyncSession, org_id: UUID, limit: int = 25) -> list[dict[str, Any]]:
    result = await db.execute(
        select(Payment)
        .where(Payment.org_id == org_id)
        .order_by(Payment.created_at.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    return [
        {
            "payment_id": str(p.id),
            "provider": p.payment_provider,
            "status": p.status,
            "amount_paise": p.amount_cents,
            "currency": p.currency,
            "paid_at": p.created_at.isoformat() if p.created_at else None,
            "reference": p.provider_payment_id,
        }
        for p in rows
    ]


# ── Provider info ───────────────────────────────────────────────────


def get_billing_provider_info() -> dict[str, Any]:
    provider = _payment_provider()
    gateway_ready = provider == "demo" or bool(
        settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET
    )
    return {
        "provider": provider,
        "gateway_ready": gateway_ready,
        "supports_live_checkout": (provider == "razorpay" and gateway_ready),
    }


# ── Reconciliation ──────────────────────────────────────────────────


async def reconcile_subscription_status(db: AsyncSession, org: Organization) -> bool:
    """Expire subscription if period ended. Returns True if changed."""
    sub = await get_org_subscription(db, org.id)
    if not sub or not sub.plan:
        return False
    if sub.plan.name not in PAID_PLAN_CODES:
        return False
    if sub.status != "active":
        return False
    if not sub.current_period_end:
        return False
    if sub.current_period_end > _utcnow():
        return False

    free_plan = await get_plan_by_code(db, FREE_PLAN_CODE)
    if not free_plan:
        return False

    sub.status = "expired"
    sub.plan_id = free_plan.id
    sub.updated_at = _utcnow()

    org_settings = dict(org.settings or {})
    org_settings["access_tier"] = "limited"
    org_settings["verification_status"] = "payment_due"
    org.settings = org_settings
    org.updated_at = _utcnow()
    await db.flush()
    return True


# ── Cancel / Resume ─────────────────────────────────────────────────


async def set_cancel_at_period_end(db: AsyncSession, org_id: UUID, *, cancel: bool) -> Subscription:
    sub = await get_org_subscription(db, org_id)
    if not sub or not sub.plan:
        raise ValueError("No active paid subscription is available to manage.")
    if sub.plan.name not in PAID_PLAN_CODES:
        raise ValueError("No active paid subscription is available to manage.")
    if sub.status != "active":
        raise ValueError("Only active subscriptions can be updated.")

    sub.cancel_at_period_end = cancel
    sub.updated_at = _utcnow()
    await db.flush()
    return sub


# ── Plan status payload (for API responses) ─────────────────────────


async def build_plan_status_payload(db: AsyncSession, org: Organization) -> dict[str, Any]:
    await reconcile_subscription_status(db, org)

    sub = await get_org_subscription(db, org.id)
    org_settings = dict(org.settings or {})

    if sub and sub.plan:
        current_plan_code = sub.plan.name
        plan_data = serialize_plan_row(sub.plan)
        sub_data = serialize_subscription(sub)
    else:
        free_plan = await get_plan_by_code(db, FREE_PLAN_CODE)
        current_plan_code = FREE_PLAN_CODE
        plan_data = serialize_plan_row(free_plan) if free_plan else {}
        sub_data = None

    payments = await get_org_payments(db, org.id)

    renewal_available = False
    renewal_available_at = None
    if sub and sub.plan and sub.plan.name in PAID_PLAN_CODES:
        if sub.current_period_end:
            renewal_available_at = sub.current_period_end.isoformat()
        if sub.status != "active":
            renewal_available = True
        elif sub.current_period_end and sub.current_period_end <= _utcnow():
            renewal_available = True

    upgrade_request = org_settings.get("upgrade_request")
    if not isinstance(upgrade_request, dict):
        upgrade_request = None

    return {
        "org_id": org.id,
        "org_name": org.display_name or org.name,
        "org_slug": org.slug,
        "access_tier": str(org_settings.get("access_tier") or "verified_enterprise"),
        "verification_status": str(org_settings.get("verification_status") or "approved"),
        "limits": deepcopy(org_settings.get("limits") or {}),
        "upgrade_request": upgrade_request,
        "current_plan_code": current_plan_code,
        "current_plan": plan_data,
        "available_plans": await get_visible_plan_catalog(db),
        "billing_provider": get_billing_provider_info()["provider"],
        "gateway_ready": bool(get_billing_provider_info()["gateway_ready"]),
        "subscription": sub_data,
        "payments": payments,
        "last_paid_plan_code": None,
        "current_plan_rank": _plan_rank(current_plan_code),
        "renewal_available": renewal_available,
        "renewal_available_at": renewal_available_at,
    }


# ── Checkout (pending state in Redis) ───────────────────────────────


def _checkout_key(org_id: UUID) -> str:
    return f"vaultic:checkout:{org_id}"


async def _store_pending_checkout(
    redis_client: aioredis.Redis,
    org_id: UUID,
    checkout: dict[str, Any],
) -> None:
    await redis_client.set(
        _checkout_key(org_id),
        json.dumps(checkout, default=str),
        ex=CHECKOUT_TTL_SECONDS,
    )


async def _get_pending_checkout(
    redis_client: aioredis.Redis, org_id: UUID
) -> Optional[dict[str, Any]]:
    raw = await redis_client.get(_checkout_key(org_id))
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


async def _clear_pending_checkout(redis_client: aioredis.Redis, org_id: UUID) -> None:
    await redis_client.delete(_checkout_key(org_id))


def _validate_checkout_request(plan_code: str, payment_method: str) -> tuple[str, str]:
    normalized_plan = str(plan_code or "").strip().lower()
    if normalized_plan not in PAID_PLAN_CODES:
        raise ValueError("Please select Go, Plus, or Pro.")
    normalized_method = str(payment_method or "upi").strip().lower()
    if normalized_method not in SUPPORTED_PAYMENT_METHODS:
        raise ValueError("Payment method must be UPI or card.")
    return normalized_plan, normalized_method


async def start_demo_checkout(
    db: AsyncSession,
    redis_client: aioredis.Redis,
    org: Organization,
    *,
    plan_code: str,
    payment_method: str,
) -> dict[str, Any]:
    normalized_plan, normalized_method = _validate_checkout_request(plan_code, payment_method)
    plan = await get_plan_by_code(db, normalized_plan)
    if not plan:
        raise ValueError("Unknown plan selected.")

    sub = await get_org_subscription(db, org.id)
    if (
        sub
        and sub.status == "active"
        and sub.plan
        and sub.plan.name == normalized_plan
        and sub.current_period_end
        and sub.current_period_end > _utcnow()
    ):
        raise ValueError("Renewal becomes available only after the current billing period ends.")

    pending = {
        "session_id": secrets.token_urlsafe(18),
        "provider": "demo",
        "plan_code": normalized_plan,
        "payment_method": normalized_method,
        "amount_paise": plan.price_monthly_cents,
        "currency": plan.currency,
        "created_at": _utcnow().isoformat(),
    }
    await _store_pending_checkout(redis_client, org.id, pending)

    return {
        "provider": "demo",
        "session_id": pending["session_id"],
        "amount_paise": pending["amount_paise"],
        "currency": pending["currency"],
        "plan_code": pending["plan_code"],
        "payment_method": pending["payment_method"],
        "mode": "embedded_demo",
    }


async def complete_demo_checkout(
    db: AsyncSession,
    redis_client: aioredis.Redis,
    org: Organization,
    *,
    session_id: str,
    payment_method: str,
) -> None:
    pending = await _get_pending_checkout(redis_client, org.id)
    if not pending or pending.get("provider") != "demo":
        raise ValueError("No demo checkout is currently pending.")
    if str(pending.get("session_id")) != str(session_id):
        raise ValueError("Checkout session does not match the pending payment.")

    normalized_method = (
        str(payment_method or pending.get("payment_method") or "upi").strip().lower()
    )
    if normalized_method not in SUPPORTED_PAYMENT_METHODS:
        raise ValueError("Payment method must be UPI or card.")

    await _activate_plan(
        db,
        org,
        plan_code=str(pending["plan_code"]),
        provider="demo",
        provider_payment_id=f"demo_pay_{secrets.token_hex(6)}",
        amount_cents=int(pending.get("amount_paise") or 0),
        currency=pending.get("currency") or settings.BILLING_CURRENCY,
    )
    await _clear_pending_checkout(redis_client, org.id)


async def start_razorpay_checkout(
    db: AsyncSession,
    redis_client: aioredis.Redis,
    org: Organization,
    *,
    plan_code: str,
    payment_method: str,
    actor_email: str,
) -> dict[str, Any]:
    provider_info = get_billing_provider_info()
    if not provider_info["gateway_ready"]:
        raise ValueError("Razorpay is not configured yet. Add API keys or switch to demo mode.")

    normalized_plan, normalized_method = _validate_checkout_request(plan_code, payment_method)
    plan = await get_plan_by_code(db, normalized_plan)
    if not plan:
        raise ValueError("Unknown plan selected.")

    sub = await get_org_subscription(db, org.id)
    if (
        sub
        and sub.status == "active"
        and sub.plan
        and sub.plan.name == normalized_plan
        and sub.current_period_end
        and sub.current_period_end > _utcnow()
    ):
        raise ValueError("Renewal becomes available only after the current billing period ends.")

    session_id = secrets.token_urlsafe(18)
    receipt = f"{org.slug[:10]}-{session_id[:10]}"

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            "https://api.razorpay.com/v1/orders",
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET,
            ),
            json={
                "amount": plan.price_monthly_cents,
                "currency": plan.currency,
                "receipt": receipt,
                "notes": {
                    "org_id": str(org.id),
                    "org_slug": org.slug,
                    "plan_code": normalized_plan,
                    "checkout_session_id": session_id,
                },
            },
        )
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            import logging

            logging.getLogger(__name__).warning(
                "Razorpay order creation failed (status=%s)",
                getattr(response, "status_code", "unknown"),
            )
            raise ValueError("Unable to create payment order with billing provider") from exc
        order = response.json()

    pending = {
        "session_id": session_id,
        "provider": "razorpay",
        "plan_code": normalized_plan,
        "payment_method": normalized_method,
        "amount_paise": int(order["amount"]),
        "currency": order["currency"],
        "razorpay_order_id": order["id"],
        "created_at": _utcnow().isoformat(),
    }
    await _store_pending_checkout(redis_client, org.id, pending)

    return {
        "provider": "razorpay",
        "mode": "razorpay_checkout",
        "session_id": session_id,
        "order_id": order["id"],
        "amount_paise": int(order["amount"]),
        "currency": order["currency"],
        "plan_code": normalized_plan,
        "payment_method": normalized_method,
        "key_id": settings.RAZORPAY_KEY_ID,
        "merchant_name": PRODUCT_NAME,
        "description": (f"{plan.display_name} subscription for {org.display_name or org.name}"),
        "prefill": {"email": actor_email or ""},
        "theme": {"color": "#111111"},
    }


async def complete_razorpay_checkout(
    db: AsyncSession,
    redis_client: aioredis.Redis,
    org: Organization,
    *,
    session_id: str,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    payment_method: str,
) -> None:
    if not settings.RAZORPAY_KEY_SECRET:
        raise ValueError("Razorpay secret is not configured.")

    pending = await _get_pending_checkout(redis_client, org.id)
    if not pending or pending.get("provider") != "razorpay":
        raise ValueError("No Razorpay checkout is currently pending.")
    if str(pending.get("session_id")) != str(session_id):
        raise ValueError("Checkout session does not match the pending payment.")
    if str(pending.get("razorpay_order_id")) != str(razorpay_order_id):
        raise ValueError("Razorpay order does not match the pending checkout.")

    expected_sig = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, str(razorpay_signature or "")):
        raise ValueError("Payment signature verification failed.")

    normalized_method = (
        str(payment_method or pending.get("payment_method") or "upi").strip().lower()
    )
    if normalized_method not in SUPPORTED_PAYMENT_METHODS:
        normalized_method = "upi"

    await _activate_plan(
        db,
        org,
        plan_code=str(pending["plan_code"]),
        provider="razorpay",
        provider_payment_id=razorpay_payment_id,
        amount_cents=int(pending.get("amount_paise") or 0),
        currency=pending.get("currency") or settings.BILLING_CURRENCY,
    )
    await _clear_pending_checkout(redis_client, org.id)


# ── Core activation ─────────────────────────────────────────────────


async def _activate_plan(
    db: AsyncSession,
    org: Organization,
    *,
    plan_code: str,
    provider: str,
    provider_payment_id: str,
    amount_cents: int,
    currency: str,
) -> None:
    normalized = plan_code.strip().lower()
    if normalized not in PAID_PLAN_CODES:
        raise ValueError("Only paid plans can be activated through checkout.")

    plan = await get_plan_by_code(db, normalized)
    if not plan:
        raise ValueError("Unknown plan selected.")

    now = _utcnow()
    cycle_days = settings.SUBSCRIPTION_CYCLE_DAYS

    sub = await get_org_subscription(db, org.id)
    if sub:
        sub.plan_id = plan.id
        sub.status = "active"
        sub.current_period_start = now
        sub.current_period_end = now + timedelta(days=cycle_days)
        sub.cancel_at_period_end = False
        sub.payment_provider = provider
        sub.updated_at = now
    else:
        sub = Subscription(
            org_id=org.id,
            plan_id=plan.id,
            status="active",
            current_period_start=now,
            current_period_end=now + timedelta(days=cycle_days),
            cancel_at_period_end=False,
            payment_provider=provider,
        )
        db.add(sub)
        await db.flush()

    payment = Payment(
        org_id=org.id,
        subscription_id=sub.id,
        amount_cents=amount_cents,
        currency=currency,
        status="succeeded",
        payment_provider=provider,
        provider_payment_id=provider_payment_id,
    )
    db.add(payment)

    org_settings = dict(org.settings or {})
    org_settings["access_tier"] = "verified_enterprise"
    org_settings["verification_status"] = "approved"
    org_settings["limits"] = {
        k: v
        for k, v in {
            "max_users": plan.max_users,
            "max_apps": plan.max_applications,
        }.items()
        if v is not None
    }
    org_settings.pop("upgrade_request", None)
    org.settings = org_settings
    org.updated_at = now
    await db.flush()


# ── Lifecycle notifications ─────────────────────────────────────────


async def process_subscription_lifecycle_notifications(
    db: AsyncSession,
    org: Organization,
    *,
    renewal_window_days: int = 3,
    cancel_window_days: int = 1,
) -> dict[str, bool]:
    from app.services.audit_service import write_audit_event
    from app.services.notification_service import (
        send_org_admin_notification,
    )

    now = _utcnow()
    result = {
        "renewal_reminder": False,
        "cancel_reminder": False,
        "expired": False,
        "updated": False,
    }

    sub = await get_org_subscription(db, org.id)
    if not sub or not sub.plan:
        return result
    if sub.plan.name not in PAID_PLAN_CODES:
        return result
    if not sub.current_period_end:
        return result

    period_end = sub.current_period_end
    seconds_remaining = (period_end - now).total_seconds()

    if seconds_remaining <= 0 and sub.status == "active":
        changed = await reconcile_subscription_status(db, org)
        if changed:
            await send_org_admin_notification(
                db=db,
                org_id=org.id,
                title="Subscription expired and plan downgraded",
                message=(
                    "Your organization's paid plan has ended,"
                    " so access has been moved back to the free"
                    " self-serve tier."
                ),
                event_key="billing.subscription_expired",
            )
            await write_audit_event(
                db,
                "org.subscription.expired",
                "organization",
                str(org.id),
                org_id=org.id,
                actor_id=None,
                metadata={
                    "org_name": org.display_name or org.name,
                    "previous_plan": sub.plan.display_name,
                },
            )
            result["expired"] = True
            result["updated"] = True
        return result

    org_settings = dict(org.settings or {})
    marks = _get_notification_marks(org_settings)
    cycle_key = period_end.date().isoformat()
    days_remaining = seconds_remaining / 86400

    if days_remaining <= renewal_window_days and cycle_key not in marks.get(
        "billing.renewal_reminder", []
    ):
        await send_org_admin_notification(
            db=db,
            org_id=org.id,
            title="Subscription renewal reminder",
            message=(
                f"Your {sub.plan.display_name} plan will renew"
                f" or expire on"
                f" {period_end.strftime('%b %d, %Y %H:%M %Z')}."
                " Review billing before the cycle ends."
            ),
            event_key="billing.renewal_reminder",
        )
        _set_notification_mark(marks, "billing.renewal_reminder", cycle_key)
        result["renewal_reminder"] = True
        result["updated"] = True

    if (
        sub.cancel_at_period_end
        and days_remaining <= cancel_window_days
        and cycle_key not in marks.get("billing.cancel_reminder", [])
    ):
        await send_org_admin_notification(
            db=db,
            org_id=org.id,
            title="Subscription cancellation reminder",
            message=(
                "Your subscription is set to end when the"
                " current cycle closes on"
                f" {period_end.strftime('%b %d, %Y %H:%M %Z')}."
                " Resume it before then if you want to avoid"
                " downgrade."
            ),
            event_key="billing.cancel_reminder",
        )
        _set_notification_mark(marks, "billing.cancel_reminder", cycle_key)
        result["cancel_reminder"] = True
        result["updated"] = True

    if result["updated"]:
        org_settings["notification_marks"] = marks
        org.settings = org_settings
        org.updated_at = now
        await db.flush()

    return result


# ── Notification marks (still in org.settings for lightweight use) ──


def _get_notification_marks(
    org_settings: dict[str, Any],
) -> dict[str, list[str]]:
    marks = org_settings.get("notification_marks")
    if not isinstance(marks, dict):
        return {}
    normalized: dict[str, list[str]] = {}
    for key, values in marks.items():
        if isinstance(values, list):
            normalized[str(key)] = [str(v) for v in values[:20]]
    return normalized


def _set_notification_mark(
    marks: dict[str, list[str]],
    event_key: str,
    cycle_key: str,
) -> None:
    values = [v for v in marks.get(event_key, []) if v != cycle_key]
    values.append(cycle_key)
    marks[event_key] = values[-12:]
