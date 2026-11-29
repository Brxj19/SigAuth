"""Migrate billing data from org.settings JSON to plans/subscriptions/payments.

Ref: specs/architecture/data-model.md §5 step 6

Revision ID: g007_migrate_billing_data
Revises: g006_seed_perms
Create Date: 2026-11-29
"""

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa

from alembic import op

revision = "g007_migrate_billing_data"
down_revision = "g006_seed_perms"
branch_labels = None
depends_on = None

PLAN_CATALOG = {
    "free": {
        "display_name": "Free",
        "max_users": 5,
        "max_applications": 2,
        "price_monthly_cents": 0,
        "price_annual_cents": 0,
        "currency": "INR",
        "is_public": True,
    },
    "go": {
        "display_name": "Go",
        "max_users": 25,
        "max_applications": 10,
        "price_monthly_cents": 100,
        "price_annual_cents": 1000,
        "currency": "INR",
        "is_public": True,
    },
    "plus": {
        "display_name": "Plus",
        "max_users": 100,
        "max_applications": 30,
        "price_monthly_cents": 300,
        "price_annual_cents": 3000,
        "currency": "INR",
        "is_public": True,
    },
    "pro": {
        "display_name": "Pro",
        "max_users": None,
        "max_applications": None,
        "price_monthly_cents": 500,
        "price_annual_cents": 5000,
        "currency": "INR",
        "is_public": True,
    },
    "enterprise_manual": {
        "display_name": "Admin Provisioned",
        "max_users": None,
        "max_applications": None,
        "price_monthly_cents": 0,
        "price_annual_cents": 0,
        "currency": "INR",
        "is_public": False,
    },
}


def _parse_iso(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Seed plans table
    plan_name_to_id: dict[str, str] = {}
    for name, info in PLAN_CATALOG.items():
        plan_id = str(uuid.uuid4())
        plan_name_to_id[name] = plan_id
        conn.execute(
            sa.text(
                "INSERT INTO plans "
                "(id, name, display_name, max_users, max_applications, "
                "price_monthly_cents, price_annual_cents, currency, is_public, "
                "created_at) "
                "VALUES (:id, :name, :display_name, :max_users, :max_apps, "
                ":price_m, :price_a, :currency, :is_public, now()) "
                "ON CONFLICT (name) DO NOTHING"
            ),
            {
                "id": plan_id,
                "name": name,
                "display_name": info["display_name"],
                "max_users": info["max_users"],
                "max_apps": info["max_applications"],
                "price_m": info["price_monthly_cents"],
                "price_a": info["price_annual_cents"],
                "currency": info["currency"],
                "is_public": info["is_public"],
            },
        )

    # Reload IDs in case ON CONFLICT skipped
    rows = conn.execute(sa.text("SELECT id, name FROM plans")).fetchall()
    plan_name_to_id = {row[1]: str(row[0]) for row in rows}

    # 2. Migrate org billing data → subscriptions + payments
    orgs = conn.execute(
        sa.text("SELECT id, settings FROM organizations WHERE settings IS NOT NULL")
    ).fetchall()

    for org_id, settings_json in orgs:
        if not isinstance(settings_json, dict):
            continue
        billing = settings_json.get("billing")
        if not isinstance(billing, dict):
            continue

        # Migrate subscription
        sub_data = billing.get("subscription")
        plan_code = billing.get("current_plan_code", "free")
        plan_id = plan_name_to_id.get(plan_code)
        if not plan_id:
            plan_id = plan_name_to_id.get("free")

        if sub_data and isinstance(sub_data, dict):
            sub_id = str(uuid.uuid4())
            status = sub_data.get("status", "active")
            if status not in (
                "active",
                "trialing",
                "past_due",
                "canceled",
                "expired",
            ):
                status = "active"
            period_start = _parse_iso(sub_data.get("current_period_start"))
            period_end = _parse_iso(sub_data.get("current_period_end"))
            cancel = bool(sub_data.get("cancel_at_period_end", False))
            provider = sub_data.get("provider")

            conn.execute(
                sa.text(
                    "INSERT INTO subscriptions "
                    "(id, org_id, plan_id, status, current_period_start, "
                    "current_period_end, cancel_at_period_end, "
                    "payment_provider, created_at, updated_at) "
                    "VALUES (:id, :org_id, :plan_id, :status, "
                    ":period_start, :period_end, :cancel, :provider, "
                    "now(), now()) "
                    "ON CONFLICT (org_id) DO NOTHING"
                ),
                {
                    "id": sub_id,
                    "org_id": str(org_id),
                    "plan_id": plan_id,
                    "status": status,
                    "period_start": period_start,
                    "period_end": period_end,
                    "cancel": cancel,
                    "provider": provider,
                },
            )

            # Migrate payments
            payments_list = billing.get("payments")
            if isinstance(payments_list, list):
                for pay in payments_list:
                    if not isinstance(pay, dict):
                        continue
                    pay_status = pay.get("status", "pending")
                    if pay_status == "paid":
                        pay_status = "succeeded"
                    if pay_status not in (
                        "pending",
                        "succeeded",
                        "failed",
                        "refunded",
                    ):
                        pay_status = "succeeded"
                    amount = int(pay.get("amount_paise") or 0)
                    currency = pay.get("currency", "INR")

                    conn.execute(
                        sa.text(
                            "INSERT INTO payments "
                            "(id, org_id, subscription_id, amount_cents, "
                            "currency, status, payment_provider, "
                            "provider_payment_id, created_at) "
                            "VALUES (:id, :org_id, :sub_id, :amount, "
                            ":currency, :status, :provider, "
                            ":provider_pay_id, :created_at)"
                        ),
                        {
                            "id": str(uuid.uuid4()),
                            "org_id": str(org_id),
                            "sub_id": sub_id,
                            "amount": amount,
                            "currency": currency,
                            "status": pay_status,
                            "provider": pay.get("provider"),
                            "provider_pay_id": pay.get("payment_id"),
                            "created_at": (
                                _parse_iso(pay.get("paid_at")) or datetime.now(timezone.utc)
                            ),
                        },
                    )


def downgrade() -> None:
    op.execute("DELETE FROM payments")
    op.execute("DELETE FROM subscriptions")
    op.execute("DELETE FROM plans")
