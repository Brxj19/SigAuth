"""Auth router: login, authorize, token, logout, userinfo, verify-email, password-reset, OIDC discovery."""

import asyncio
import base64
import hmac
import json
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from jose import JWTError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_user, get_db, get_redis
from app.logging_config import get_logger
from app.middleware.dynamic_cors import _origin_from_uri
from app.middleware.rate_limit import (
    enforce_introspect_rate_limit,
    enforce_token_rate_limit,
    enforce_userinfo_rate_limit,
    extract_basic_auth_credentials,
    extract_client_ip,
)
from app.models.authorization_code import AuthorizationCode
from app.models.organization import Organization
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.schemas.signup import (
    OrganizationSelfServeResendEmailOtpRequest,
    OrganizationSelfServeSignupRequest,
    OrganizationSelfServeSignupResponse,
    OrganizationSelfServeVerifyEmailOtpRequest,
    OrganizationSelfServeVerifyEmailOtpResponse,
    PublicSignupAdminSummary,
    PublicSignupOrganizationSummary,
)
from app.schemas.token import UserInfoResponse
from app.schemas.user import (
    LoginMfaVerifyRequest,
    LoginRequest,
    LoginResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.services.application_service import get_application_by_client_id
from app.services.audit_service import write_audit_event
from app.services.auth_page_renderer import (
    login_error_page,
    render_authorize_backup_codes_page,
    render_authorize_consent_page,
    render_authorize_login_page,
    render_authorize_mfa_page,
    render_authorize_transition_page,
    render_logged_out_page,
)
from app.services.auth_service import (
    AuthError,
    authenticate_primary_credentials,
    authorize_and_issue_tokens,
    issue_login_success,
    resolve_application_access,
)
from app.services.browser_session_service import (
    attach_browser_session_cookie,
    clear_browser_session_cookie,
    create_browser_session,
    get_browser_session_with_meta,
    read_browser_session_id,
    resolve_org_session_lifetime,
    revoke_all_browser_sessions_for_user,
    revoke_browser_session,
    touch_browser_session,
)
from app.services.consent_service import (
    consent_covers_scopes,
    get_active_consent,
    record_consent,
)
from app.services.email_service import (
    flush_email_queue_background,
    send_password_reset_email,
    send_verification_code_email,
)
from app.services.mfa_service import (
    MFA_ISSUER_NAME,
    build_totp_qr_data_url,
    build_totp_uri,
    count_recovery_codes,
    create_mfa_challenge,
    decrypt_totp_secret,
    delete_mfa_challenge,
    encrypt_totp_secret,
    generate_recovery_codes,
    generate_totp_secret,
    get_mfa_challenge,
    get_mfa_requirement,
    get_user_recovery_method,
    get_user_totp_method,
    record_failed_mfa_challenge_attempt,
    save_recovery_codes,
    save_totp_method,
    serialize_recovery_codes,
    verify_and_consume_recovery_code,
    verify_totp_code,
)
from app.services.notification_service import (
    send_admin_activity_notification,
    send_notification_event,
    send_org_admin_notification,
)
from app.services.organization_service import (
    build_self_serve_settings,
    create_organization_with_admin,
    get_org_access_tier,
    get_organization,
    get_organization_by_slug,
)
from app.services.permission_service import narrow_to_app_scope
from app.services.security_events import log_login_failure, log_mfa_failure, log_mfa_success
from app.services.session_service import register_provider_session, revoke_provider_session
from app.services.token_service import (
    get_token_by_jti,
    get_user_token_jtis,
    issue_access_token,
    issue_id_token,
    issue_refresh_token,
    revoke_all_user_tokens,
    revoke_token,
    revoke_token_family,
)
from app.services.user_service import (
    get_user,
    get_user_by_email,
    get_user_groups,
    resolve_rbac,
    update_password,
    verify_user_email,
)
from app.utils.crypto_utils import (
    DUMMY_BCRYPT_HASH,
    MAX_PASSWORD_LENGTH,
    generate_auth_code,
    generate_reset_token,
    hash_password,
    hmac_sha256_sign,
    pkce_verify,
    validate_password_policy_async,
    verify_email_verification_token,
    verify_password,
)
from app.utils.jwt_utils import (
    ADMIN_CONSOLE_AUDIENCE,
    build_audience_claims,
    build_jwks,
    compute_at_hash,
    verify_token,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1", tags=["auth"])
SELF_SERVE_SIGNUP_VERIFICATION_PREFIX = "vaultic:signup_verification"
SELF_SERVE_SIGNUP_MAX_OTP_ATTEMPTS = 5
AUTH_STATE_KEY_PREFIX = "vaultic:auth_state"
AUTH_STATE_TTL_SECONDS = 600
AUTH_CODE_TTL_MINUTES = 5
HTTPS_CSRF_COOKIE_NAME = "__Host-vaultic_csrf"
HTTP_CSRF_COOKIE_NAME = "vaultic_csrf"


def _auth_state_key(tx_id: str) -> str:
    return f"{AUTH_STATE_KEY_PREFIX}:{tx_id}"


def _csrf_cookie_secure() -> bool:
    return settings.ISSUER_URL.strip().lower().startswith("https://")


def _csrf_cookie_name() -> str:
    return HTTPS_CSRF_COOKIE_NAME if _csrf_cookie_secure() else HTTP_CSRF_COOKIE_NAME


def _compute_csrf_token(tx_id: str, csrf_nonce: str) -> str:
    """Derive a flow-bound CSRF token (never equal to session ID; defeats cookie tossing)."""
    key = f"vaultic:csrf:{settings.ADMIN_SECRET}"
    return hmac_sha256_sign(key, f"{tx_id}:{csrf_nonce}")


def _attach_csrf_cookie(response: Response, csrf_token: str) -> None:
    response.set_cookie(
        key=_csrf_cookie_name(),
        value=csrf_token,
        max_age=AUTH_STATE_TTL_SECONDS,
        httponly=True,
        secure=_csrf_cookie_secure(),
        samesite="strict",
        path="/",
    )


def _clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(
        key=_csrf_cookie_name(),
        httponly=True,
        secure=_csrf_cookie_secure(),
        samesite="strict",
        path="/",
    )


def _require_csrf_presence_and_origin(request: Request, form_csrf_token: str) -> None:
    """Reject missing CSRF cookie/form token or cross-origin POST before looking up tx in Redis."""
    req_origin = _origin_from_uri(request.headers.get("origin"))
    issuer_origin = _origin_from_uri(settings.ISSUER_URL)
    if req_origin and issuer_origin and req_origin != issuer_origin:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "csrf_validation_failed",
                "error_description": "Cross-origin form submission rejected.",
            },
        )
    cookie_val = (request.cookies.get(_csrf_cookie_name()) or "").strip()
    submitted_val = (form_csrf_token or "").strip()
    if not cookie_val or not submitted_val or not hmac.compare_digest(cookie_val, submitted_val):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "csrf_validation_failed",
                "error_description": "Invalid or missing CSRF token.",
            },
        )


def _validate_csrf_token(
    request: Request,
    form_csrf_token: str,
    tx_id: str,
    auth_state: dict,
) -> None:
    """Validate double-submit CSRF cookie + form token + HMAC binding to auth flow (SEC-01)."""
    _require_csrf_presence_and_origin(request, form_csrf_token)
    submitted_val = (form_csrf_token or "").strip()
    csrf_nonce = str(auth_state.get("csrf_nonce") or "")
    if not csrf_nonce:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "csrf_validation_failed",
                "error_description": "Invalid or missing CSRF token.",
            },
        )
    expected = _compute_csrf_token(tx_id, csrf_nonce)
    if not hmac.compare_digest(submitted_val, expected):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "csrf_validation_failed",
                "error_description": "Invalid or missing CSRF token.",
            },
        )


def _generate_email_verification_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _self_serve_signup_verification_key(challenge_token: str) -> str:
    return f"{SELF_SERVE_SIGNUP_VERIFICATION_PREFIX}:{challenge_token}"


async def _create_self_serve_signup_verification_challenge(
    redis: aioredis.Redis,
    *,
    organization_name: str,
    organization_slug: str,
    admin_email: str,
    admin_password_hash: str,
    admin_first_name: Optional[str],
    admin_last_name: Optional[str],
) -> tuple[str, str]:
    challenge_token = secrets.token_urlsafe(24)
    verification_code = _generate_email_verification_code()
    payload = {
        "organization_name": organization_name,
        "organization_slug": organization_slug,
        "admin_email": admin_email,
        "admin_password_hash": admin_password_hash,
        "admin_first_name": admin_first_name,
        "admin_last_name": admin_last_name,
        "code": verification_code,
        "attempts": 0,
    }
    await redis.setex(
        _self_serve_signup_verification_key(challenge_token),
        settings.EMAIL_VERIFICATION_OTP_TTL_MINUTES * 60,
        json.dumps(payload),
    )
    return challenge_token, verification_code


async def _get_self_serve_signup_verification_challenge(
    redis: aioredis.Redis,
    challenge_token: str,
) -> Optional[dict]:
    raw = await redis.get(_self_serve_signup_verification_key(challenge_token))
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


async def _delete_self_serve_signup_verification_challenge(
    redis: aioredis.Redis,
    challenge_token: str,
) -> None:
    await redis.delete(_self_serve_signup_verification_key(challenge_token))


async def invalidate_active_reset_tokens(db: AsyncSession, user_id: UUID) -> None:
    """Expire any outstanding password reset tokens for the user."""
    now = datetime.now(timezone.utc)
    await db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.purpose == "reset",
            PasswordResetToken.used.is_(False),
            PasswordResetToken.expires_at > now,
        )
        .values(expires_at=now)
    )


def _slugify_org_name(name: str) -> str:
    """Convert organization name to a safe slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")
    return cleaned or "org"


async def _resolve_available_org_slug(db: AsyncSession, preferred_slug: str) -> str:
    """Return preferred slug if free, otherwise append numeric suffix."""
    candidate = preferred_slug
    suffix = 2
    while True:
        existing = await get_organization_by_slug(db, candidate)
        if not existing:
            return candidate
        candidate = f"{preferred_slug}-{suffix}"
        suffix += 1


async def _finalize_authorization_success(
    *,
    db: AsyncSession,
    user: User,
    auth_state: dict,
    request: Request,
) -> str:
    """Create 5-minute authorization code and return properly encoded client redirect URL."""
    code = generate_auth_code()
    scopes = auth_state.get("scope", "openid").split()

    auth_code = AuthorizationCode(
        code=code,
        user_id=user.id,
        client_id=auth_state["client_id"],
        org_id=user.org_id,
        redirect_uri=auth_state["redirect_uri"],
        scopes=scopes,
        code_challenge=auth_state.get("code_challenge"),
        nonce=auth_state.get("nonce"),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=AUTH_CODE_TTL_MINUTES),
    )
    db.add(auth_code)
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()

    await write_audit_event(
        db,
        "user.login.success",
        "user",
        str(user.id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={
            "ip_address": request.client.host if request.client else "",
            "user_agent": request.headers.get("user-agent", ""),
            "client_id": auth_state["client_id"],
            "login_flow": "oidc_authorize",
        },
    )

    parsed = urlsplit(str(auth_state["redirect_uri"]))
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    query_pairs.append(("code", code))
    client_state = auth_state.get("state")
    if client_state is not None and str(client_state) != "":
        query_pairs.append(("state", str(client_state)))
    return urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urlencode(query_pairs), parsed.fragment)
    )


async def _attach_browser_sso_cookie(
    response: Response,
    *,
    db: AsyncSession,
    redis: aioredis.Redis,
    user: User,
    request: Request,
    client_id: str = "admin-console",
    token_jti: str = "",
) -> None:
    # Rotate away any pre-existing browser session cookie to prevent session fixation (SEC-05)
    prior_session_id = read_browser_session_id(request)
    if prior_session_id:
        await revoke_browser_session(redis, prior_session_id)

    max_lifetime = await resolve_org_session_lifetime(db, user.org_id)
    browser_session_id = await create_browser_session(
        redis,
        user_id=str(user.id),
        org_id=str(user.org_id),
        email=user.email,
        client_id=client_id,
        token_jti=token_jti,
        user_agent=request.headers.get("user-agent", ""),
        ip_address=request.client.host if request.client else "",
        max_lifetime_seconds=max_lifetime,
    )
    attach_browser_session_cookie(response, browser_session_id, max_age=max_lifetime)


def _append_state_to_redirect_url(redirect_url: str, state: Optional[str]) -> str:
    """Append OIDC logout state to a validated redirect URL."""
    if not state:
        return redirect_url

    parsed = urlsplit(redirect_url)
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    query_pairs.append(("state", state))
    return urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urlencode(query_pairs), parsed.fragment)
    )


def _extract_client_id_from_hint_claims(claims: dict) -> Optional[str]:
    """Resolve a client_id from standard OIDC token audiences."""
    audience = claims.get("aud")
    if isinstance(audience, list):
        return str(audience[0]) if audience else None
    if audience:
        return str(audience)
    return None


async def _resolve_logout_redirect(
    *,
    db: AsyncSession,
    client_id: Optional[str],
    post_logout_redirect_uri: Optional[str],
    hint_claims: Optional[dict],
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Validate logout redirect target against the registered client application."""
    effective_client_id = client_id or (
        _extract_client_id_from_hint_claims(hint_claims or {}) if hint_claims else None
    )
    if not post_logout_redirect_uri:
        return None, effective_client_id, None
    if not effective_client_id:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "client_id or id_token_hint is required when post_logout_redirect_uri is provided",
            },
        )

    app = await get_application_by_client_id(db, effective_client_id)
    if not app or app.status != "active":
        raise HTTPException(
            400,
            detail={"error": "invalid_client", "error_description": "Unknown or inactive client"},
        )

    if post_logout_redirect_uri not in (app.post_logout_redirect_uris or []):
        raise HTTPException(
            400,
            detail={
                "error": "invalid_post_logout_redirect_uri",
                "error_description": "post_logout_redirect_uri does not match any registered logout redirect URIs",
            },
        )

    return post_logout_redirect_uri, effective_client_id, app.name


async def _attempt_authorize_with_browser_session(
    *,
    request: Request,
    db: AsyncSession,
    redis: aioredis.Redis,
    tx_id: str,
    auth_state: dict,
) -> Optional[HTMLResponse]:
    browser_session_id = read_browser_session_id(request)
    request_ua = request.headers.get("user-agent", "")
    browser_session, failure_reason, failure_meta = await get_browser_session_with_meta(
        redis, browser_session_id, user_agent=request_ua
    )
    if not browser_session:
        if failure_reason == "ua_mismatch":
            audit_org_id = None
            audit_actor_id = None
            try:
                if failure_meta.get("org_id"):
                    audit_org_id = UUID(str(failure_meta["org_id"]))
                if failure_meta.get("user_id"):
                    audit_actor_id = UUID(str(failure_meta["user_id"]))
            except ValueError:
                pass
            await write_audit_event(
                db,
                "session.binding_mismatch",
                "session",
                str(failure_meta.get("session_fingerprint") or "unknown"),
                org_id=audit_org_id,
                actor_id=audit_actor_id,
                metadata={"reason": "user_agent_mismatch", "flow": "oidc_authorize"},
            )
            csrf_token = _compute_csrf_token(tx_id, str(auth_state.get("csrf_nonce") or ""))
            response = HTMLResponse(
                content=render_authorize_login_page(
                    tx_id=tx_id, csrf_token=csrf_token, auth_state=auth_state
                ),
                status_code=200,
            )
            clear_browser_session_cookie(response)
            _attach_csrf_cookie(response, csrf_token)
            return response
        return None

    user = await get_user(db, UUID(str(browser_session.get("user_id"))))
    if not user or user.status != "active":
        await revoke_browser_session(redis, browser_session_id)
        csrf_token = _compute_csrf_token(tx_id, str(auth_state.get("csrf_nonce") or ""))
        response = HTMLResponse(
            content=render_authorize_login_page(
                tx_id=tx_id, csrf_token=csrf_token, auth_state=auth_state
            ),
            status_code=200,
        )
        clear_browser_session_cookie(response)
        _attach_csrf_cookie(response, csrf_token)
        return response

    roles, permissions = await resolve_rbac(db, user.id, user.org_id, redis=redis)
    user_groups = await get_user_groups(db, user.id)
    app_access = await resolve_application_access(
        db,
        user,
        str(auth_state["client_id"]),
        roles,
        user_groups,
        effective_permissions=permissions,
    )
    if not app_access["access_allowed"]:
        response = HTMLResponse(
            content=login_error_page(
                tx_id,
                app_access["access_error"]
                or "You are not authorized to access this application. Contact your administrator.",
            ),
            status_code=403,
        )
        await touch_browser_session(redis, str(browser_session_id), browser_session)
        return response

    still_valid = await touch_browser_session(redis, str(browser_session_id), browser_session)
    if not still_valid:
        return None

    # Consent gate: third-party apps require explicit consent
    prompt_value = auth_state.get("prompt")
    is_first_party = auth_state.get("is_first_party", False)
    requested_scopes = auth_state.get("requested_scopes") or ["openid"]
    application_id_str = auth_state.get("application_id")
    needs_consent = False

    if not is_first_party and application_id_str:
        if prompt_value == "consent":
            needs_consent = True
        else:
            existing_consent = await get_active_consent(db, user.id, UUID(application_id_str))
            if not existing_consent or not consent_covers_scopes(
                existing_consent, requested_scopes
            ):
                needs_consent = True

    if needs_consent:
        if prompt_value == "none":
            error_params = urlencode(
                {
                    "error": "consent_required",
                    "state": auth_state.get("state") or "",
                }
            )
            return RedirectResponse(
                url=f"{auth_state['redirect_uri']}?{error_params}", status_code=302
            )
        # Store user_id in auth_state for consent page
        auth_state["consent_user_id"] = str(user.id)
        ttl = await redis.ttl(_auth_state_key(tx_id))
        remaining_ttl = int(ttl) if ttl and int(ttl) > 0 else AUTH_STATE_TTL_SECONDS
        await redis.set(_auth_state_key(tx_id), json.dumps(auth_state), ex=remaining_ttl)
        csrf_token = _compute_csrf_token(tx_id, str(auth_state.get("csrf_nonce") or ""))
        response = HTMLResponse(
            content=render_authorize_consent_page(
                tx_id=tx_id,
                csrf_token=csrf_token,
                auth_state=auth_state,
                user_email=user.email,
            ),
            status_code=200,
        )
        _attach_csrf_cookie(response, csrf_token)
        return response

    await redis.delete(_auth_state_key(tx_id))
    redirect_url = await _finalize_authorization_success(
        db=db,
        user=user,
        auth_state=auth_state,
        request=request,
    )
    response = HTMLResponse(
        content=render_authorize_transition_page(
            redirect_url=redirect_url,
            auth_state=auth_state,
        ),
        status_code=200,
    )
    _clear_csrf_cookie(response)
    return response


# ─── POST /signup/organization ──────────────────────────────────────
@router.post(
    "/signup/organization", response_model=OrganizationSelfServeSignupResponse, status_code=201
)
async def self_serve_signup_organization(
    body: OrganizationSelfServeSignupRequest,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Self-serve public signup: stage org + admin creation until email OTP is verified."""
    existing_user = await get_user_by_email(db, body.admin_email)
    if existing_user:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "email_already_registered",
                "error_description": "That admin email is already registered. Sign in or use password reset.",
            },
        )

    preferred_slug = (
        (body.organization_slug or _slugify_org_name(body.organization_name)).strip().lower()
    )
    preferred_slug = re.sub(r"-{2,}", "-", preferred_slug).strip("-")
    if not re.fullmatch(r"[a-z0-9\\-]{2,100}", preferred_slug or ""):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_slug",
                "error_description": "Organization slug must contain only lowercase letters, numbers, and hyphens.",
            },
        )

    org_name_taken = await db.execute(
        select(Organization).where(
            Organization.name == body.organization_name.strip(), Organization.deleted_at.is_(None)
        )
    )
    if org_name_taken.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail={
                "error": "organization_name_taken",
                "error_description": "An organization with this name already exists.",
            },
        )

    slug = await _resolve_available_org_slug(db, preferred_slug)

    # Validate password policy + HIBP before hashing and staging in Redis (SEC-08, SEC-10)
    valid_pw, pw_err = await validate_password_policy_async(db, body.admin_password, org_id=None)
    if not valid_pw:
        raise HTTPException(
            status_code=400,
            detail={"error": "invalid_password", "error_description": pw_err},
        )
    admin_password_hash = hash_password(body.admin_password)

    challenge_token, verification_code = await _create_self_serve_signup_verification_challenge(
        redis,
        organization_name=body.organization_name.strip(),
        organization_slug=slug,
        admin_email=body.admin_email,
        admin_password_hash=admin_password_hash,
        admin_first_name=body.admin_first_name,
        admin_last_name=body.admin_last_name,
    )
    await send_verification_code_email(
        db,
        body.admin_email,
        verification_code,
    )

    return OrganizationSelfServeSignupResponse(
        message="Your signup is pending email verification. Enter the 6-digit code to create your organization and activate the admin account.",
        organization=PublicSignupOrganizationSummary(
            name=body.organization_name.strip(),
            slug=slug,
            status="pending_verification",
            access_tier="limited",
            verification_status="pending_email_verification",
        ),
        admin_user=PublicSignupAdminSummary(
            email=body.admin_email,
            first_name=body.admin_first_name,
            last_name=body.admin_last_name,
        ),
        email_verification_required=True,
        verification_challenge_token=challenge_token,
        verification_expires_in_seconds=settings.EMAIL_VERIFICATION_OTP_TTL_MINUTES * 60,
    )


@router.post(
    "/signup/organization/verify-email-otp",
    response_model=OrganizationSelfServeVerifyEmailOtpResponse,
)
async def verify_self_serve_signup_email_otp(
    body: OrganizationSelfServeVerifyEmailOtpRequest,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    challenge = await _get_self_serve_signup_verification_challenge(redis, body.challenge_token)
    if not challenge:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "verification_code_expired",
                "error_description": "The verification code expired. Request a new one.",
            },
        )

    if not hmac.compare_digest(str(challenge.get("code") or ""), body.code):
        key = _self_serve_signup_verification_key(body.challenge_token)
        exhausted = False
        if hasattr(redis, "eval"):
            from app.services.mfa_service import _INCR_CHALLENGE_ATTEMPT_LUA

            exhausted = bool(
                int(
                    await redis.eval(
                        _INCR_CHALLENGE_ATTEMPT_LUA,
                        1,
                        key,
                        str(SELF_SERVE_SIGNUP_MAX_OTP_ATTEMPTS),
                    )
                )
            )
        else:
            attempts = int(challenge.get("attempts") or 0) + 1
            if attempts >= SELF_SERVE_SIGNUP_MAX_OTP_ATTEMPTS:
                await _delete_self_serve_signup_verification_challenge(redis, body.challenge_token)
                exhausted = True
            else:
                challenge["attempts"] = attempts
                ttl = await redis.ttl(key) if hasattr(redis, "ttl") else 60
                if ttl is not None and int(ttl) <= 0:
                    await _delete_self_serve_signup_verification_challenge(
                        redis, body.challenge_token
                    )
                    exhausted = True
                else:
                    await redis.set(key, json.dumps(challenge), ex=int(ttl or 60), xx=True)

        if exhausted:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "verification_code_expired",
                    "error_description": "Too many invalid verification attempts. Start signup again.",
                },
            )
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_verification_code",
                "error_description": "That verification code is incorrect.",
            },
        )

    existing_user = await get_user_by_email(db, str(challenge["admin_email"]))
    if existing_user:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "email_already_registered",
                "error_description": "That admin email is already registered. Start signup again with a different email.",
            },
        )

    org_name_taken = await db.execute(
        select(Organization).where(
            Organization.name == str(challenge["organization_name"]).strip(),
            Organization.deleted_at.is_(None),
        )
    )
    if org_name_taken.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail={
                "error": "organization_name_taken",
                "error_description": "An organization with this name already exists. Start signup again with a different name.",
            },
        )

    slug = await _resolve_available_org_slug(
        db, str(challenge["organization_slug"]).strip().lower()
    )
    try:
        org, user, _ = await create_organization_with_admin(
            db=db,
            name=str(challenge["organization_name"]).strip(),
            slug=slug,
            admin_email=str(challenge["admin_email"]).strip(),
            admin_password_hash=str(challenge["admin_password_hash"]),
            admin_first_name=challenge.get("admin_first_name"),
            admin_last_name=challenge.get("admin_last_name"),
            display_name=str(challenge["organization_name"]).strip(),
            org_settings=build_self_serve_settings(),
            require_password_setup=False,
        )
    except ValueError as exc:
        raise HTTPException(
            400, detail={"error": "invalid_signup_data", "error_description": str(exc)}
        )

    user.email_verified = True
    user.updated_at = datetime.now(timezone.utc)

    await write_audit_event(
        db=db,
        event_type="org.self_serve_signup",
        resource_type="organization",
        resource_id=str(org.id),
        org_id=org.id,
        actor_id=user.id,
        metadata={
            "org_name": org.name,
            "org_slug": org.slug,
            "signup_origin": "self_serve",
            "access_tier": get_org_access_tier(org.settings),
        },
    )

    await send_admin_activity_notification(
        db=db,
        org_id=org.id,
        actor_user_id=user.id,
        title="Self-serve organization created",
        message=f"{user.email} created organization {org.display_name or org.name} on the free self-serve tier.",
        event_key="org.self_serve_signup",
    )
    await _delete_self_serve_signup_verification_challenge(redis, body.challenge_token)

    return OrganizationSelfServeVerifyEmailOtpResponse(
        message="Email verified successfully. You can now sign in as the organization admin.",
        organization=PublicSignupOrganizationSummary(
            id=org.id,
            name=org.name,
            slug=org.slug,
            status=org.status,
            access_tier=get_org_access_tier(org.settings),
            verification_status=str((org.settings or {}).get("verification_status") or "pending"),
        ),
        admin_user=PublicSignupAdminSummary(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
        ),
    )


@router.post("/signup/organization/resend-email-otp")
async def resend_self_serve_signup_email_otp(
    body: OrganizationSelfServeResendEmailOtpRequest,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    challenge = await _get_self_serve_signup_verification_challenge(redis, body.challenge_token)
    if not challenge:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "verification_code_expired",
                "error_description": "The verification code expired. Start signup again.",
            },
        )

    verification_code = _generate_email_verification_code()
    updated_payload = {
        "organization_name": challenge["organization_name"],
        "organization_slug": challenge["organization_slug"],
        "admin_email": challenge["admin_email"],
        "admin_password_hash": challenge["admin_password_hash"],
        "admin_first_name": challenge.get("admin_first_name"),
        "admin_last_name": challenge.get("admin_last_name"),
        "code": verification_code,
        "attempts": 0,
    }
    await redis.setex(
        _self_serve_signup_verification_key(body.challenge_token),
        settings.EMAIL_VERIFICATION_OTP_TTL_MINUTES * 60,
        json.dumps(updated_payload),
    )
    await send_verification_code_email(
        db,
        str(challenge["admin_email"]),
        verification_code,
    )
    return {
        "message": "A new verification code has been sent.",
        "verification_expires_in_seconds": settings.EMAIL_VERIFICATION_OTP_TTL_MINUTES * 60,
    }


# ─── POST /login ─────────────────────────────────────────────────────
@router.post("/login", response_model=LoginResponse)
async def login_endpoint(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Authenticate user and return ID token."""
    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")

    try:
        user = await authenticate_primary_credentials(db, redis, body.email, body.password, ip, ua)
        mfa_requirement = await get_mfa_requirement(db, user)

        if mfa_requirement == "verify":
            challenge_token = await create_mfa_challenge(
                redis,
                user_id=user.id,
                email=user.email,
                flow="login",
                challenge_type="verify",
                client_id="admin-console",
                ip_address=ip,
                user_agent=ua,
            )
            await db.commit()
            return LoginResponse(
                mfa_required=True,
                challenge_token=challenge_token,
                message="Enter the 6-digit code from Google Authenticator to continue.",
            )

        if mfa_requirement == "setup":
            secret = generate_totp_secret()
            otpauth_url = build_totp_uri(secret, user.email)
            challenge_token = await create_mfa_challenge(
                redis,
                user_id=user.id,
                email=user.email,
                flow="login",
                challenge_type="setup",
                client_id="admin-console",
                ip_address=ip,
                user_agent=ua,
                pending_secret=secret,
            )
            await db.commit()
            return LoginResponse(
                mfa_setup_required=True,
                challenge_token=challenge_token,
                manual_entry_key=secret,
                otpauth_url=otpauth_url,
                qr_code_data_url=build_totp_qr_data_url(otpauth_url),
                message="Set up Google Authenticator to finish signing in.",
            )

        result = await issue_login_success(db, redis, user, ip, ua)
        await db.commit()
        session_jti = str(result.pop("session_jti", "") or "")
        response = JSONResponse(content=result)
        await _attach_browser_sso_cookie(
            response,
            db=db,
            redis=redis,
            user=user,
            request=request,
            client_id="admin-console",
            token_jti=session_jti,
        )
        return response
    except AuthError as e:
        raise HTTPException(
            status_code=e.status_code, detail={"error": e.error, "error_description": e.description}
        )


@router.post("/login/mfa/verify", response_model=LoginResponse)
async def login_mfa_verify_endpoint(
    body: LoginMfaVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Complete admin-console login after MFA verification or setup."""
    challenge = await get_mfa_challenge(redis, body.challenge_token)
    if not challenge or challenge.get("flow") != "login":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "mfa_challenge_expired",
                "error_description": "The MFA challenge expired. Sign in again.",
            },
        )

    user = await get_user(db, UUID(challenge["user_id"]))
    if not user or user.status != "active":
        raise HTTPException(
            status_code=401,
            detail={
                "error": "account_inactive",
                "error_description": "Account is no longer available for sign-in.",
            },
        )

    challenge_type = str(challenge.get("challenge_type") or "verify")
    issued_backup_codes: list[str] = []
    if challenge_type == "setup":
        pending_secret = str(challenge.get("pending_secret") or "")
        if not pending_secret or not verify_totp_code(pending_secret, body.code):
            exhausted = await record_failed_mfa_challenge_attempt(redis, body.challenge_token)
            await write_audit_event(
                db,
                "user.mfa.challenge.failure",
                "user",
                str(user.id),
                org_id=user.org_id,
                actor_id=user.id,
                metadata={"flow": "login", "challenge_type": "setup", "exhausted": exhausted},
            )
            await db.commit()
            raise HTTPException(
                status_code=401,
                detail={
                    "error": "mfa_challenge_expired" if exhausted else "invalid_mfa_code",
                    "error_description": (
                        "Too many invalid authenticator attempts. Sign in again."
                        if exhausted
                        else "Authenticator code is invalid."
                    ),
                },
            )

        user.mfa_enabled = True
        await save_totp_method(db, user.id, encrypt_totp_secret(pending_secret))
        issued_backup_codes = generate_recovery_codes()
        await save_recovery_codes(db, user.id, serialize_recovery_codes(issued_backup_codes))
        user.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await write_audit_event(
            db,
            "user.mfa.enabled",
            "user",
            str(user.id),
            org_id=user.org_id,
            actor_id=user.id,
            metadata={"flow": "login", "issuer": MFA_ISSUER_NAME},
        )
    else:
        totp_method = await get_user_totp_method(db, user.id)
        secret = decrypt_totp_secret(totp_method.secret) if totp_method else None
        totp_valid = bool(secret and verify_totp_code(secret, body.code))
        if not totp_valid:
            recovery_method = await get_user_recovery_method(db, user.id)
            recovery_code_valid, updated_recovery_codes, remaining_codes = (
                verify_and_consume_recovery_code(
                    recovery_method.secret if recovery_method else None,
                    body.code,
                )
            )
            if recovery_code_valid:
                if recovery_method:
                    recovery_method.secret = updated_recovery_codes
                    await db.flush()
                user.updated_at = datetime.now(timezone.utc)
                await db.flush()
                await write_audit_event(
                    db,
                    "user.mfa.recovery_code.used",
                    "user",
                    str(user.id),
                    org_id=user.org_id,
                    actor_id=user.id,
                    metadata={"flow": "login", "remaining_recovery_codes": remaining_codes},
                )
            else:
                exhausted = await record_failed_mfa_challenge_attempt(redis, body.challenge_token)
                await write_audit_event(
                    db,
                    "user.mfa.challenge.failure",
                    "user",
                    str(user.id),
                    org_id=user.org_id,
                    actor_id=user.id,
                    metadata={"flow": "login", "challenge_type": "verify", "exhausted": exhausted},
                )
                log_mfa_failure(user_id=user.id, method="totp")
                await db.commit()
                raise HTTPException(
                    status_code=401,
                    detail={
                        "error": "mfa_challenge_expired" if exhausted else "invalid_mfa_code",
                        "error_description": (
                            "Too many invalid MFA attempts. Sign in again."
                            if exhausted
                            else "Authenticator or backup code is invalid."
                        ),
                    },
                )

    log_mfa_success(user_id=user.id, method=challenge_type)
    await delete_mfa_challenge(redis, body.challenge_token)
    result = await issue_login_success(
        db=db,
        redis=redis,
        user=user,
        ip_address=str(challenge.get("ip_address") or ""),
        user_agent=str(challenge.get("user_agent") or ""),
        client_id=str(challenge.get("client_id") or "admin-console"),
    )
    await write_audit_event(
        db,
        "user.mfa.challenge.success",
        "user",
        str(user.id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"flow": "login", "challenge_type": challenge_type},
    )
    result["backup_codes"] = issued_backup_codes
    recovery_method = await get_user_recovery_method(db, user.id)
    result["recovery_codes_remaining"] = count_recovery_codes(
        recovery_method.secret if recovery_method else None
    )
    await db.commit()
    session_jti = str(result.pop("session_jti", "") or "")
    response = JSONResponse(content=result)
    await _attach_browser_sso_cookie(
        response,
        db=db,
        redis=redis,
        user=user,
        request=request,
        client_id=str(challenge.get("client_id") or "admin-console"),
        token_jti=session_jti,
    )
    return response


# ─── GET /authorize ──────────────────────────────────────────────────
@router.get("/authorize")
async def authorize_endpoint(
    request: Request,
    response_type: str = Query(...),
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    scope: str = Query("openid"),
    state: str = Query(...),
    nonce: Optional[str] = Query(None),
    code_challenge: Optional[str] = Query(None),
    code_challenge_method: Optional[str] = Query(None),
    prompt: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """OIDC Authorization endpoint — validates client and redirects to login page."""
    # Validate prompt parameter
    if prompt and prompt not in ("none", "login", "consent"):
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "Unsupported prompt value. Supported: none, login, consent.",
            },
        )

    # Validate response_type
    if response_type != "code":
        raise HTTPException(
            400,
            detail={
                "error": "unsupported_response_type",
                "error_description": "Only response_type=code is supported",
            },
        )

    # Validate client
    app = await get_application_by_client_id(db, client_id)
    if not app or app.status != "active":
        raise HTTPException(
            400,
            detail={"error": "invalid_client", "error_description": "Unknown or inactive client"},
        )

    # Exact match redirect_uri
    if redirect_uri not in (app.redirect_uris or []):
        raise HTTPException(
            400,
            detail={
                "error": "invalid_redirect_uri",
                "error_description": "redirect_uri does not match any registered URIs",
            },
        )

    requested_scopes = [item for item in scope.split() if item]
    if not requested_scopes:
        requested_scopes = ["openid"]

    invalid_scopes = [item for item in requested_scopes if item not in (app.allowed_scopes or [])]
    if invalid_scopes:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_scope",
                "error_description": f"Requested scopes are not allowed for this application: {', '.join(invalid_scopes)}",
            },
        )

    # PKCE required for spa/native
    if app.app_type in ("spa", "native") and not code_challenge:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "code_challenge is required for SPA and native applications",
            },
        )

    # code_challenge_method must be S256
    if code_challenge and code_challenge_method and code_challenge_method != "S256":
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "Only S256 code_challenge_method is supported",
            },
        )

    # Store pending auth state under a server-generated opaque tx_id (SEC-06a, SEC-01)
    tx_id = secrets.token_urlsafe(32)
    csrf_nonce = secrets.token_urlsafe(32)
    auth_state = {
        "client_id": client_id,
        "application_id": str(app.id),
        "is_first_party": bool(app.is_first_party),
        "client_name": app.name,
        "client_logo_url": app.logo_url,
        "redirect_uri": redirect_uri,
        "scope": " ".join(requested_scopes),
        "requested_scopes": requested_scopes,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": code_challenge_method or ("S256" if code_challenge else None),
        "prompt": prompt,
        "csrf_nonce": csrf_nonce,
    }
    await redis.set(_auth_state_key(tx_id), json.dumps(auth_state), ex=AUTH_STATE_TTL_SECONDS)

    # prompt=login forces re-authentication, skip SSO
    if prompt != "login":
        browser_sso_response = await _attempt_authorize_with_browser_session(
            request=request,
            db=db,
            redis=redis,
            tx_id=tx_id,
            auth_state=auth_state,
        )
        if browser_sso_response is not None:
            await db.commit()
            return browser_sso_response

    # prompt=none requires silent auth — if we got here, there's no session
    if prompt == "none":
        error_params = urlencode({"error": "login_required", "state": state})
        return RedirectResponse(url=f"{redirect_uri}?{error_params}", status_code=302)

    return RedirectResponse(
        url=f"/api/v1/authorize/login-page?tx={quote(tx_id, safe='')}",
        status_code=302,
    )


# ─── GET /authorize/login-page ───────────────────────────────────────
@router.get("/authorize/login-page", response_class=HTMLResponse)
async def authorize_login_page(
    request: Request,
    tx: str = Query(...),
    error_message: Optional[str] = Query(None, alias="error"),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Serve the HTML login form for the authorization flow with flow-bound CSRF cookie."""
    state_data = await redis.get(_auth_state_key(tx))
    if not state_data:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_state",
                "error_description": "Authorization state not found or expired",
            },
        )

    auth_state = json.loads(state_data)
    if not error_message:
        browser_sso_response = await _attempt_authorize_with_browser_session(
            request=request,
            db=db,
            redis=redis,
            tx_id=tx,
            auth_state=auth_state,
        )
        if browser_sso_response is not None:
            await db.commit()
            return browser_sso_response

    # Rotate csrf_nonce on every login-page render to prevent same-site Login CSRF (SEC-01)
    next_csrf_nonce = secrets.token_urlsafe(32)
    auth_state["csrf_nonce"] = next_csrf_nonce
    ttl = await redis.ttl(_auth_state_key(tx)) if hasattr(redis, "ttl") else AUTH_STATE_TTL_SECONDS
    remaining_ttl = int(ttl) if ttl and int(ttl) > 0 else AUTH_STATE_TTL_SECONDS
    await redis.set(_auth_state_key(tx), json.dumps(auth_state), ex=remaining_ttl)

    csrf_token = _compute_csrf_token(tx, next_csrf_nonce)
    response = HTMLResponse(
        content=render_authorize_login_page(
            tx_id=tx,
            csrf_token=csrf_token,
            auth_state=auth_state,
            error_message=error_message,
        )
    )
    _attach_csrf_cookie(response, csrf_token)
    return response


# ─── POST /authorize/submit ──────────────────────────────────────────
@router.post("/authorize/submit")
async def authorize_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    tx: str = Form(...),
    csrf_token: str = Form(""),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Process the authorization login form submission (CSRF-protected)."""
    _require_csrf_presence_and_origin(request, csrf_token)

    state_data = await redis.get(_auth_state_key(tx))
    if not state_data:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_state",
                "error_description": "Authorization state not found or expired",
            },
        )

    auth_state = json.loads(state_data)
    _validate_csrf_token(request, csrf_token, tx, auth_state)

    if len(password) > MAX_PASSWORD_LENGTH:
        verify_password("over-length-timing-pad", DUMMY_BCRYPT_HASH)
        log_login_failure(
            email=email, reason="over_length_password", client_id=str(auth_state.get("client_id"))
        )
        return HTMLResponse(
            content=login_error_page(tx, "Invalid email or password"), status_code=401
        )

    try:
        user = await authenticate_primary_credentials(
            db=db,
            redis=redis,
            email=email,
            password=password,
            ip_address=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
            client_id=str(auth_state["client_id"]),
        )
    except AuthError as exc:
        log_login_failure(email=email, reason=exc.error, client_id=str(auth_state.get("client_id")))
        await db.commit()
        return HTMLResponse(
            content=login_error_page(tx, exc.description), status_code=exc.status_code
        )

    # Authorize this user for the requested application before issuing auth code.
    roles, permissions = await resolve_rbac(db, user.id, user.org_id, redis=redis)
    user_groups = await get_user_groups(db, user.id)
    app_access = await resolve_application_access(
        db,
        user,
        str(auth_state["client_id"]),
        roles,
        user_groups,
        effective_permissions=permissions,
    )
    if not app_access["access_allowed"]:
        return HTMLResponse(
            content=login_error_page(
                tx,
                app_access["access_error"]
                or "You are not authorized to access this application. Contact your administrator.",
            ),
            status_code=403,
        )

    mfa_requirement = await get_mfa_requirement(db, user)
    if mfa_requirement in {"verify", "setup"}:
        # Rotate CSRF nonce when stepping up into MFA verification (SEC-01)
        next_csrf_nonce = secrets.token_urlsafe(32)
        auth_state["csrf_nonce"] = next_csrf_nonce
        await redis.set(_auth_state_key(tx), json.dumps(auth_state), ex=AUTH_STATE_TTL_SECONDS)
        rotated_csrf = _compute_csrf_token(tx, next_csrf_nonce)

        pending_secret = generate_totp_secret() if mfa_requirement == "setup" else None
        qr_code_data_url = None
        if pending_secret:
            qr_code_data_url = build_totp_qr_data_url(build_totp_uri(pending_secret, user.email))
        challenge_token = await create_mfa_challenge(
            redis,
            user_id=user.id,
            email=user.email,
            flow="authorize",
            challenge_type="setup" if mfa_requirement == "setup" else "verify",
            client_id=str(auth_state["client_id"]),
            ip_address=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
            state=tx,
            pending_secret=pending_secret,
        )
        await db.commit()
        response = HTMLResponse(
            content=render_authorize_mfa_page(
                tx_id=tx,
                csrf_token=rotated_csrf,
                challenge_token=challenge_token,
                auth_state=auth_state,
                challenge_type="setup" if mfa_requirement == "setup" else "verify",
                manual_entry_key=pending_secret,
                qr_code_data_url=qr_code_data_url,
            ),
            status_code=200,
        )
        _attach_csrf_cookie(response, rotated_csrf)
        return response

    # Consent gate for third-party apps after login
    is_first_party = auth_state.get("is_first_party", False)
    requested_scopes = auth_state.get("requested_scopes") or ["openid"]
    application_id_str = auth_state.get("application_id")
    prompt_value = auth_state.get("prompt")

    if not is_first_party and application_id_str:
        needs_consent = prompt_value == "consent"
        if not needs_consent:
            existing_consent = await get_active_consent(db, user.id, UUID(application_id_str))
            needs_consent = not existing_consent or not consent_covers_scopes(
                existing_consent, requested_scopes
            )
        if needs_consent:
            auth_state["consent_user_id"] = str(user.id)
            await redis.set(_auth_state_key(tx), json.dumps(auth_state), ex=AUTH_STATE_TTL_SECONDS)
            rotated_csrf = _compute_csrf_token(tx, str(auth_state.get("csrf_nonce") or ""))
            await db.commit()
            response = HTMLResponse(
                content=render_authorize_consent_page(
                    tx_id=tx,
                    csrf_token=rotated_csrf,
                    auth_state=auth_state,
                    user_email=user.email,
                ),
                status_code=200,
            )
            _attach_csrf_cookie(response, rotated_csrf)
            await _attach_browser_sso_cookie(
                response, db=db, redis=redis, user=user, request=request
            )
            return response

    # Clean up state
    await redis.delete(_auth_state_key(tx))

    redirect_url = await _finalize_authorization_success(
        db=db,
        user=user,
        auth_state=auth_state,
        request=request,
    )
    await db.commit()
    response = HTMLResponse(
        content=render_authorize_transition_page(
            redirect_url=redirect_url,
            auth_state=auth_state,
        ),
        status_code=200,
    )
    _clear_csrf_cookie(response)
    await _attach_browser_sso_cookie(response, db=db, redis=redis, user=user, request=request)
    return response


@router.post("/authorize/mfa-submit")
async def authorize_mfa_submit(
    request: Request,
    challenge_token: str = Form(...),
    tx: str = Form(...),
    csrf_token: str = Form(""),
    code: str = Form(...),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Complete MFA challenge for authorize/login-page flow (CSRF-protected)."""
    _require_csrf_presence_and_origin(request, csrf_token)

    auth_state_raw = await redis.get(_auth_state_key(tx))
    if not auth_state_raw:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_state",
                "error_description": "Authorization state not found or expired",
            },
        )
    auth_state = json.loads(auth_state_raw)
    _validate_csrf_token(request, csrf_token, tx, auth_state)

    challenge = await get_mfa_challenge(redis, challenge_token)
    if (
        not challenge
        or challenge.get("flow") != "authorize"
        or not hmac.compare_digest(str(challenge.get("state") or ""), tx)
    ):
        return HTMLResponse(
            content=login_error_page(tx, "MFA challenge expired. Sign in again."),
            status_code=400,
        )

    user = await get_user(db, UUID(challenge["user_id"]))
    if not user or user.status != "active":
        return HTMLResponse(
            content=login_error_page(tx, "Account is no longer available."), status_code=401
        )

    current_csrf = _compute_csrf_token(tx, str(auth_state.get("csrf_nonce") or ""))
    challenge_type = str(challenge.get("challenge_type") or "verify")
    issued_backup_codes: list[str] = []
    if challenge_type == "setup":
        pending_secret = str(challenge.get("pending_secret") or "")
        if not pending_secret or not verify_totp_code(pending_secret, code):
            exhausted = await record_failed_mfa_challenge_attempt(redis, challenge_token)
            await write_audit_event(
                db,
                "user.mfa.challenge.failure",
                "user",
                str(user.id),
                org_id=user.org_id,
                actor_id=user.id,
                metadata={"flow": "authorize", "challenge_type": "setup", "exhausted": exhausted},
            )
            await db.commit()
            if exhausted:
                return HTMLResponse(
                    content=login_error_page(
                        tx, "Too many invalid authenticator attempts. Sign in again."
                    ),
                    status_code=401,
                )
            retry_resp = HTMLResponse(
                content=render_authorize_mfa_page(
                    tx_id=tx,
                    csrf_token=current_csrf,
                    challenge_token=challenge_token,
                    auth_state=auth_state,
                    challenge_type="setup",
                    manual_entry_key=pending_secret,
                    qr_code_data_url=build_totp_qr_data_url(
                        build_totp_uri(pending_secret, user.email)
                    )
                    if pending_secret
                    else None,
                    error_message="Authenticator code is invalid.",
                ),
                status_code=401,
            )
            _attach_csrf_cookie(retry_resp, current_csrf)
            return retry_resp
        user.mfa_enabled = True
        await save_totp_method(db, user.id, encrypt_totp_secret(pending_secret))
        issued_backup_codes = generate_recovery_codes()
        await save_recovery_codes(db, user.id, serialize_recovery_codes(issued_backup_codes))
        user.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await write_audit_event(
            db,
            "user.mfa.enabled",
            "user",
            str(user.id),
            org_id=user.org_id,
            actor_id=user.id,
            metadata={"flow": "authorize", "issuer": MFA_ISSUER_NAME},
        )
    else:
        totp_method = await get_user_totp_method(db, user.id)
        secret = decrypt_totp_secret(totp_method.secret) if totp_method else None
        totp_valid = bool(secret and verify_totp_code(secret, code))
        if not totp_valid:
            recovery_method = await get_user_recovery_method(db, user.id)
            recovery_code_valid, updated_recovery_codes, remaining_codes = (
                verify_and_consume_recovery_code(
                    recovery_method.secret if recovery_method else None,
                    code,
                )
            )
            if recovery_code_valid:
                if recovery_method:
                    recovery_method.secret = updated_recovery_codes
                    await db.flush()
                user.updated_at = datetime.now(timezone.utc)
                await db.flush()
                await write_audit_event(
                    db,
                    "user.mfa.recovery_code.used",
                    "user",
                    str(user.id),
                    org_id=user.org_id,
                    actor_id=user.id,
                    metadata={"flow": "authorize", "remaining_recovery_codes": remaining_codes},
                )
            else:
                exhausted = await record_failed_mfa_challenge_attempt(redis, challenge_token)
                await write_audit_event(
                    db,
                    "user.mfa.challenge.failure",
                    "user",
                    str(user.id),
                    org_id=user.org_id,
                    actor_id=user.id,
                    metadata={
                        "flow": "authorize",
                        "challenge_type": "verify",
                        "exhausted": exhausted,
                    },
                )
                await db.commit()
                if exhausted:
                    return HTMLResponse(
                        content=login_error_page(
                            tx, "Too many invalid MFA attempts. Sign in again."
                        ),
                        status_code=401,
                    )
                retry_resp = HTMLResponse(
                    content=render_authorize_mfa_page(
                        tx_id=tx,
                        csrf_token=current_csrf,
                        challenge_token=challenge_token,
                        auth_state=auth_state,
                        challenge_type="verify",
                        error_message="Authenticator or backup code is invalid.",
                    ),
                    status_code=401,
                )
                _attach_csrf_cookie(retry_resp, current_csrf)
                return retry_resp

    await write_audit_event(
        db,
        "user.mfa.challenge.success",
        "user",
        str(user.id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"flow": "authorize", "challenge_type": challenge_type},
    )

    await delete_mfa_challenge(redis, challenge_token)

    # Consent gate for third-party apps after MFA
    is_first_party_mfa = auth_state.get("is_first_party", False)
    requested_scopes_mfa = auth_state.get("requested_scopes") or ["openid"]
    app_id_str_mfa = auth_state.get("application_id")
    prompt_mfa = auth_state.get("prompt")

    if not is_first_party_mfa and app_id_str_mfa:
        needs_consent_mfa = prompt_mfa == "consent"
        if not needs_consent_mfa:
            existing_mfa_consent = await get_active_consent(db, user.id, UUID(app_id_str_mfa))
            needs_consent_mfa = not existing_mfa_consent or not consent_covers_scopes(
                existing_mfa_consent, requested_scopes_mfa
            )
        if needs_consent_mfa:
            auth_state["consent_user_id"] = str(user.id)
            await redis.set(_auth_state_key(tx), json.dumps(auth_state), ex=AUTH_STATE_TTL_SECONDS)
            current_csrf_for_consent = _compute_csrf_token(
                tx, str(auth_state.get("csrf_nonce") or "")
            )
            await db.commit()
            response = HTMLResponse(
                content=render_authorize_consent_page(
                    tx_id=tx,
                    csrf_token=current_csrf_for_consent,
                    auth_state=auth_state,
                    user_email=user.email,
                ),
                status_code=200,
            )
            _attach_csrf_cookie(response, current_csrf_for_consent)
            await _attach_browser_sso_cookie(
                response, db=db, redis=redis, user=user, request=request
            )
            return response

    await redis.delete(_auth_state_key(tx))
    redirect_url = await _finalize_authorization_success(
        db=db,
        user=user,
        auth_state=auth_state,
        request=request,
    )
    if issued_backup_codes:
        await db.commit()
        response = HTMLResponse(
            content=render_authorize_backup_codes_page(
                redirect_url=redirect_url,
                auth_state=auth_state,
                backup_codes=issued_backup_codes,
            ),
            status_code=200,
        )
        _clear_csrf_cookie(response)
        await _attach_browser_sso_cookie(response, db=db, redis=redis, user=user, request=request)
        return response
    await db.commit()
    response = HTMLResponse(
        content=render_authorize_transition_page(
            redirect_url=redirect_url,
            auth_state=auth_state,
        ),
        status_code=200,
    )
    _clear_csrf_cookie(response)
    await _attach_browser_sso_cookie(response, db=db, redis=redis, user=user, request=request)
    return response


# ─── POST /authorize/consent ─────────────────────────────────────────
@router.post("/authorize/consent")
async def authorize_consent_submit(
    request: Request,
    tx: str = Form(...),
    csrf_token: str = Form(""),
    decision: str = Form(...),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Handle user consent decision (approve or deny)."""
    _require_csrf_presence_and_origin(request, csrf_token)

    state_data = await redis.get(_auth_state_key(tx))
    if not state_data:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_state",
                "error_description": "Authorization state not found or expired",
            },
        )

    auth_state = json.loads(state_data)
    _validate_csrf_token(request, csrf_token, tx, auth_state)

    consent_user_id = auth_state.get("consent_user_id")
    if not consent_user_id:
        raise HTTPException(
            400, detail={"error": "invalid_state", "error_description": "No user in consent state"}
        )

    user = await get_user(db, UUID(consent_user_id))
    if not user or user.status != "active":
        raise HTTPException(
            403,
            detail={"error": "account_inactive", "error_description": "User account is not active"},
        )

    redirect_uri = auth_state.get("redirect_uri", "")
    state_param = auth_state.get("state", "")

    if decision != "approve":
        await redis.delete(_auth_state_key(tx))
        error_params = urlencode(
            {
                "error": "access_denied",
                "error_description": "The user denied the consent request.",
                "state": state_param,
            }
        )
        return RedirectResponse(url=f"{redirect_uri}?{error_params}", status_code=302)

    # Record consent
    application_id_str = auth_state.get("application_id")
    requested_scopes = auth_state.get("requested_scopes") or ["openid"]
    if application_id_str:
        await record_consent(
            db,
            user_id=user.id,
            application_id=UUID(application_id_str),
            org_id=user.org_id,
            scopes=requested_scopes,
        )

    await write_audit_event(
        db,
        "user.consent.granted",
        "user_consent",
        str(user.id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={
            "client_id": auth_state.get("client_id"),
            "application_id": application_id_str,
            "scopes": requested_scopes,
        },
    )

    await redis.delete(_auth_state_key(tx))
    redirect_url = await _finalize_authorization_success(
        db=db,
        user=user,
        auth_state=auth_state,
        request=request,
    )
    await db.commit()
    response = HTMLResponse(
        content=render_authorize_transition_page(
            redirect_url=redirect_url,
            auth_state=auth_state,
        ),
        status_code=200,
    )
    _clear_csrf_cookie(response)
    await _attach_browser_sso_cookie(response, db=db, redis=redis, user=user, request=request)
    return response


# ─── POST /token ─────────────────────────────────────────────────────
@router.post("/token")
async def token_endpoint(
    request: Request,
    grant_type: str = Form(...),
    code: Optional[str] = Form(None),
    redirect_uri: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    client_secret: Optional[str] = Form(None),
    code_verifier: Optional[str] = Form(None),
    refresh_token: Optional[str] = Form(None),
    scope: Optional[str] = Form(None),
    _: None = Depends(enforce_token_rate_limit),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Token endpoint supporting authorization_code, refresh_token, and client_credentials grants."""
    # Support RFC 6749 §2.3.1 client_secret_basic consistently with enforce_token_rate_limit
    basic_client_id, basic_client_secret = extract_basic_auth_credentials(
        request.headers.get("authorization", "")
    )
    effective_client_id = basic_client_id or client_id
    effective_client_secret = basic_client_secret or client_secret

    if grant_type == "authorization_code":
        return await _handle_auth_code_grant(
            db, redis, request, code, redirect_uri, effective_client_id, code_verifier
        )
    elif grant_type == "refresh_token":
        return await _handle_refresh_token_grant(
            db, redis, request, refresh_token, effective_client_id
        )
    elif grant_type == "client_credentials":
        return await _handle_client_credentials_grant(
            db, effective_client_id, effective_client_secret, scope
        )
    else:
        raise HTTPException(
            400,
            detail={
                "error": "unsupported_grant_type",
                "error_description": f"Grant type '{grant_type}' is not supported",
            },
        )


async def _handle_auth_code_grant(db, redis, request, code, redirect_uri, client_id, code_verifier):
    """Handle authorization_code grant type."""
    if not code or not redirect_uri or not client_id:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "code, redirect_uri, and client_id are required",
            },
        )

    now = datetime.now(timezone.utc)

    # Fetch auth code
    result = await db.execute(select(AuthorizationCode).where(AuthorizationCode.code == code))
    auth_code = result.scalar_one_or_none()

    if not auth_code:
        raise HTTPException(
            400,
            detail={"error": "invalid_grant", "error_description": "Invalid authorization code"},
        )

    # OIDC-05: auth code reuse → revoke all tokens issued from this code
    if auth_code.used_at is not None:
        await revoke_token_family(db, auth_code.user_id, auth_code.client_id, reason="code_reuse")
        await write_audit_event(
            db,
            "token.code_reuse_detected",
            "authorization_code",
            code,
            org_id=auth_code.org_id,
            actor_id=auth_code.user_id,
            metadata={"client_id": auth_code.client_id},
        )
        await db.commit()
        raise HTTPException(
            400,
            detail={
                "error": "invalid_grant",
                "error_description": "Authorization code has already been used",
            },
        )

    # Verify not expired
    if auth_code.expires_at < now:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_grant",
                "error_description": "Authorization code has expired",
            },
        )

    # Verify redirect_uri matches
    if auth_code.redirect_uri != redirect_uri:
        raise HTTPException(
            400,
            detail={"error": "invalid_grant", "error_description": "redirect_uri does not match"},
        )

    # Verify client_id matches
    if auth_code.client_id != client_id:
        raise HTTPException(
            400, detail={"error": "invalid_grant", "error_description": "client_id does not match"}
        )

    # PKCE verification
    if auth_code.code_challenge:
        if not code_verifier:
            raise HTTPException(
                400,
                detail={
                    "error": "invalid_request",
                    "error_description": "code_verifier is required",
                },
            )
        if not pkce_verify(code_verifier, auth_code.code_challenge):
            raise HTTPException(
                400,
                detail={"error": "invalid_grant", "error_description": "PKCE verification failed"},
            )

    # Atomically consume the code so concurrent exchanges cannot both succeed.
    consume_result = await db.execute(
        update(AuthorizationCode)
        .where(
            AuthorizationCode.code == code,
            AuthorizationCode.used_at.is_(None),
        )
        .values(used_at=now)
    )
    if consume_result.rowcount != 1:
        await db.rollback()
        await revoke_token_family(db, auth_code.user_id, auth_code.client_id, reason="code_reuse")
        await db.commit()
        raise HTTPException(
            400,
            detail={
                "error": "invalid_grant",
                "error_description": "Authorization code has already been used",
            },
        )

    auth_code.used_at = now
    await db.flush()

    # Get user & fail closed on inactive user, org, or application
    user = await get_user(db, auth_code.user_id)
    if not user or user.status != "active":
        raise HTTPException(
            403,
            detail={
                "error": "account_inactive",
                "error_description": "User account is not active",
            },
        )

    user_org = await get_organization(db, user.org_id)
    if not user.is_super_admin and (not user_org or user_org.status != "active"):
        raise HTTPException(
            403,
            detail={
                "error": "organization_inactive",
                "error_description": "Organization is not active",
            },
        )

    # Get app config
    app = await get_application_by_client_id(db, client_id)
    if client_id != ADMIN_CONSOLE_AUDIENCE and (not app or app.status != "active"):
        raise HTTPException(
            400,
            detail={
                "error": "invalid_client",
                "error_description": "Application is not active",
            },
        )

    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")

    try:
        result = await authorize_and_issue_tokens(
            db=db,
            redis=redis,
            user=user,
            client_id=client_id,
            scopes=auth_code.scopes or ["openid"],
            nonce=auth_code.nonce,
            id_token_lifetime=app.id_token_lifetime if app else None,
            access_token_lifetime=app.access_token_lifetime if app else None,
            refresh_token_enabled=app.refresh_token_enabled if app else False,
            ip_address=ip,
            user_agent=ua,
        )
    except AuthError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"error": exc.error, "error_description": exc.description},
        )
    if not result:
        raise HTTPException(
            400, detail={"error": "invalid_grant", "error_description": "Token exchange failed"}
        )
    await db.commit()
    return JSONResponse(content=result)


async def _handle_refresh_token_grant(db, redis, request, refresh_token_str, client_id):
    """Handle refresh_token grant type with rotation and reuse detection."""
    if not refresh_token_str or not client_id:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "refresh_token and client_id are required",
            },
        )

    # Look up token by jti
    token_record = await get_token_by_jti(db, refresh_token_str)
    if not token_record or token_record.token_type != "refresh":
        raise HTTPException(
            400, detail={"error": "invalid_grant", "error_description": "Invalid refresh token"}
        )

    # Reuse detection: if already revoked → revoke entire family
    if token_record.revoked:
        await revoke_token_family(db, token_record.user_id, token_record.client_id)
        await write_audit_event(
            db,
            "token.refresh.reuse_detected",
            "token",
            refresh_token_str,
            org_id=token_record.org_id,
            actor_id=token_record.user_id,
            metadata={"client_id": token_record.client_id},
        )
        await db.commit()
        raise HTTPException(
            400,
            detail={
                "error": "invalid_grant",
                "error_description": "Refresh token reuse detected — all tokens revoked",
            },
        )

    # Verify not expired
    if token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            400, detail={"error": "invalid_grant", "error_description": "Refresh token expired"}
        )

    # Verify client_id matches
    if token_record.client_id != client_id:
        raise HTTPException(
            400, detail={"error": "invalid_grant", "error_description": "client_id does not match"}
        )

    # Rotate: revoke old refresh token
    await revoke_token(db, refresh_token_str, reason="rotated")

    # Get user & fail closed on inactive user or inactive organization
    user = await get_user(db, token_record.user_id)
    if not user or user.status != "active":
        await revoke_token_family(db, token_record.user_id, client_id)
        await db.commit()
        raise HTTPException(
            403,
            detail={"error": "account_inactive", "error_description": "User account is not active"},
        )

    user_org = await get_organization(db, user.org_id)
    if not user.is_super_admin and (not user_org or user_org.status != "active"):
        await revoke_token_family(db, user.id, client_id)
        await db.commit()
        raise HTTPException(
            403,
            detail={
                "error": "organization_inactive",
                "error_description": "Organization is not active",
            },
        )

    # Resolve RBAC
    roles, permissions = await resolve_rbac(db, user.id, user.org_id, redis=redis)
    if user.is_super_admin:
        roles = ["super_admin"]
        permissions = ["*"]
    user_groups = await get_user_groups(db, user.id)
    name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email
    app = await get_application_by_client_id(db, client_id)
    if client_id != ADMIN_CONSOLE_AUDIENCE and (app is None or app.status != "active"):
        await revoke_token_family(db, user.id, client_id)
        await db.commit()
        raise HTTPException(
            403,
            detail={"error": "access_denied", "error_description": "Application is not active"},
        )
    access = await resolve_application_access(
        db, user, client_id, roles, user_groups, effective_permissions=permissions
    )
    if not access["access_allowed"]:
        await revoke_token_family(db, user.id, client_id)
        await db.commit()
        raise HTTPException(
            403, detail={"error": "access_denied", "error_description": access["access_error"]}
        )
    authorized_app_groups = access["authorized_app_groups"]
    app_roles = access["app_roles"]

    if client_id != ADMIN_CONSOLE_AUDIENCE and app is not None:
        token_permissions = sorted(
            await narrow_to_app_scope(
                db,
                permissions,
                app.id,
                app.org_id,
                is_super_admin=user.is_super_admin,
                requested_scopes=token_record.scopes,
            )
        )
    else:
        token_permissions = permissions

    inherited_family_id = token_record.family_id
    auth_time_value = int(datetime.now(timezone.utc).timestamp())

    # Access Token first (need it for at_hash in ID token)
    at_hash_value = None
    if settings.ACCESS_TOKENS_ENABLED:
        at_str, _, _ = await issue_access_token(
            db=db,
            sub=str(user.id),
            org_id=user.org_id,
            is_super_admin=user.is_super_admin,
            client_id=client_id,
            email=user.email,
            email_verified=user.email_verified,
            name=name,
            given_name=user.first_name or "",
            family_name=user.last_name or "",
            scopes=token_record.scopes,
            roles=roles,
            permissions=token_permissions,
            groups=[group["name"] for group in user_groups],
            group_ids=[str(group["id"]) for group in user_groups],
            app_groups=[group["name"] for group in authorized_app_groups],
            app_group_ids=[str(group["id"]) for group in authorized_app_groups],
            app_roles=app_roles,
            lifetime=app.access_token_lifetime if app else None,
            family_id=inherited_family_id,
        )
        at_hash_value = compute_at_hash(at_str)

    # ID Token with at_hash and auth_time
    id_token_str, jti, expires_in = await issue_id_token(
        db=db,
        user_id=user.id,
        email=user.email,
        email_verified=user.email_verified,
        name=name,
        given_name=user.first_name or "",
        family_name=user.last_name or "",
        org_id=user.org_id,
        is_super_admin=user.is_super_admin,
        client_id=client_id,
        roles=roles,
        permissions=token_permissions,
        groups=[group["name"] for group in user_groups],
        group_ids=[str(group["id"]) for group in user_groups],
        app_groups=[group["name"] for group in authorized_app_groups],
        app_group_ids=[str(group["id"]) for group in authorized_app_groups],
        app_roles=app_roles,
        scopes=token_record.scopes,
        at_hash=at_hash_value,
        auth_time=auth_time_value,
        lifetime=app.id_token_lifetime if app else None,
        family_id=inherited_family_id,
    )

    await register_provider_session(
        db=db,
        redis=redis,
        jti=jti,
        user_id=str(user.id),
        client_id=client_id,
        ip_address=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", ""),
        expires_in=expires_in,
    )

    # Issue new refresh token (inherits family)
    new_refresh = await issue_refresh_token(
        db,
        user.id,
        user.org_id,
        client_id,
        token_record.scopes,
        family_id=inherited_family_id,
    )

    result = {
        "id_token": id_token_str,
        "refresh_token": new_refresh,
        "token_type": "Bearer",
        "expires_in": expires_in,
    }

    if settings.ACCESS_TOKENS_ENABLED:
        result["access_token"] = at_str

    await write_audit_event(
        db,
        "token.refreshed",
        "token",
        jti,
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"jti": jti, "client_id": client_id, "scopes": token_record.scopes},
    )
    await db.commit()
    return JSONResponse(content=result)


async def _handle_client_credentials_grant(db, client_id, client_secret, scope_str):
    """Handle client_credentials grant type (M2M)."""
    if not client_id or not client_secret:
        raise HTTPException(
            400,
            detail={
                "error": "invalid_request",
                "error_description": "client_id and client_secret are required",
            },
        )

    app = await get_application_by_client_id(db, client_id)
    if not app or app.status != "active":
        raise HTTPException(
            401,
            detail={"error": "invalid_client", "error_description": "Unknown or inactive client"},
        )

    if app.app_type != "m2m":
        raise HTTPException(
            400,
            detail={
                "error": "unauthorized_client",
                "error_description": "client_credentials grant only allowed for M2M applications",
            },
        )

    # Verify client_secret
    if not app.client_secret or not verify_password(client_secret, app.client_secret):
        raise HTTPException(
            401,
            detail={"error": "invalid_client", "error_description": "Invalid client credentials"},
        )

    app_org = await get_organization(db, app.org_id)
    if not app_org or app_org.status != "active":
        raise HTTPException(
            403,
            detail={
                "error": "organization_inactive",
                "error_description": "Organization is not active",
            },
        )

    allowed_scopes_set = set(app.allowed_scopes or [])
    if scope_str:
        requested_scopes = scope_str.split()
        disallowed = [s for s in requested_scopes if s not in allowed_scopes_set]
        if disallowed:
            raise HTTPException(
                400,
                detail={
                    "error": "invalid_scope",
                    "error_description": "One or more requested scopes are not allowed for this application",
                },
            )
        scopes = requested_scopes
    else:
        scopes = list(app.allowed_scopes or [])
    m2m_permissions = sorted(
        await narrow_to_app_scope(
            db,
            set(),
            app.id,
            app.org_id,
            is_super_admin=True,
            requested_scopes=scopes,
        )
    )

    at_str, at_jti, at_exp = await issue_access_token(
        db=db,
        sub=client_id,
        org_id=app.org_id,
        is_super_admin=False,
        client_id=client_id,
        email=None,
        email_verified=None,
        name=None,
        given_name=None,
        family_name=None,
        scopes=scopes,
        roles=[],
        permissions=m2m_permissions,
        groups=[],
        group_ids=[],
        app_groups=[],
        app_group_ids=[],
        app_roles=[],
        lifetime=app.access_token_lifetime,
    )

    await write_audit_event(
        db,
        "token.client_credentials.issued",
        "token",
        at_jti,
        org_id=app.org_id,
        actor_id=None,
        metadata={"client_id": client_id, "scopes": scopes, "jti": at_jti},
    )
    await db.commit()
    return JSONResponse(
        content={
            "access_token": at_str,
            "token_type": "Bearer",
            "expires_in": at_exp,
        }
    )


# ─── POST /logout ────────────────────────────────────────────────────
@router.get("/logout")
async def oidc_logout_endpoint(
    request: Request,
    client_id: Optional[str] = Query(None),
    post_logout_redirect_uri: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    id_token_hint: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """OIDC-style end-session endpoint for browser redirects from client applications."""
    hint_claims: Optional[dict] = None
    if id_token_hint:
        try:
            hint_claims = verify_token(id_token_hint)
        except JWTError as exc:
            logger.warning("Invalid id_token_hint on logout: %s", type(exc).__name__)
            raise HTTPException(
                400,
                detail={
                    "error": "invalid_token_hint",
                    "error_description": "Invalid id_token_hint",
                },
            )

    redirect_url, effective_client_id, client_name = await _resolve_logout_redirect(
        db=db,
        client_id=client_id,
        post_logout_redirect_uri=post_logout_redirect_uri,
        hint_claims=hint_claims,
    )

    if hint_claims:
        hinted_jti = hint_claims.get("jti")
        hinted_sub = hint_claims.get("sub")
        hinted_org_id = hint_claims.get("org_id")
        if hinted_jti:
            await revoke_provider_session(
                db=db, redis=redis, jti=str(hinted_jti), reason="oidc_logout"
            )
        if hinted_sub and hinted_org_id:
            try:
                hinted_user_id = UUID(str(hinted_sub))
                hinted_org_uuid = UUID(str(hinted_org_id))
            except (TypeError, ValueError):
                hinted_user_id = None
                hinted_org_uuid = None
            if hinted_user_id and hinted_org_uuid:
                await write_audit_event(
                    db,
                    "user.logout",
                    "user",
                    str(hinted_user_id),
                    org_id=hinted_org_uuid,
                    actor_id=hinted_user_id,
                    metadata={
                        "logout_flow": "oidc_end_session",
                        "client_id": effective_client_id
                        or _extract_client_id_from_hint_claims(hint_claims),
                    },
                )

    await revoke_browser_session(redis, read_browser_session_id(request))
    final_redirect_url = _append_state_to_redirect_url(redirect_url, state)
    response = HTMLResponse(
        content=render_logged_out_page(
            redirect_url=final_redirect_url,
            client_name=client_name,
        ),
        status_code=200,
    )
    clear_browser_session_cookie(response)
    await db.commit()
    return response


@router.post("/logout", status_code=204)
async def logout_endpoint(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Logout: revoke ID Token and clear session."""
    jti = current_user.get("jti")

    if jti:
        await revoke_provider_session(db=db, redis=redis, jti=jti, reason="logout")

        await write_audit_event(
            db,
            "token.revoked",
            "token",
            jti,
            org_id=current_user["org_id"],
            actor_id=current_user["user_id"],
            metadata={"jti": jti, "revoke_reason": "logout"},
        )

    await revoke_browser_session(redis, read_browser_session_id(request))

    response = Response(status_code=204)
    clear_browser_session_cookie(response)
    return response


# ─── GET /userinfo ────────────────────────────────────────────────────
@router.get("/userinfo", response_model=UserInfoResponse)
async def userinfo_endpoint(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """UserInfo endpoint: returns current user data with freshly resolved & app-narrowed RBAC."""
    await enforce_userinfo_rate_limit(request, current_user)
    user = current_user["user"]
    client_id = str(current_user["claims"].get("aud") or "")
    roles, permissions = await resolve_rbac(db, user.id, user.org_id, redis=redis)
    if user.is_super_admin:
        roles = ["super_admin"]
        permissions = ["*"]

    app_groups: list[str] = []
    app_group_ids: list[str] = []
    app_roles: list[str] = []
    narrowed_permissions = permissions

    if client_id != ADMIN_CONSOLE_AUDIENCE:
        if not client_id:
            narrowed_permissions = []
        else:
            user_groups = await get_user_groups(db, user.id)
            access = await resolve_application_access(
                db, user, client_id, roles, user_groups, effective_permissions=permissions
            )
            app_obj = access.get("app")
            if access["access_allowed"] and app_obj is not None and app_obj.status == "active":
                app_groups = [group["name"] for group in access["authorized_app_groups"]]
                app_group_ids = [str(group["id"]) for group in access["authorized_app_groups"]]
                app_roles = access["app_roles"]
                token_scopes = str(current_user["claims"].get("scope") or "").split()
                narrowed_permissions = sorted(
                    await narrow_to_app_scope(
                        db,
                        permissions,
                        app_obj.id,
                        app_obj.org_id,
                        is_super_admin=user.is_super_admin,
                        requested_scopes=token_scopes or None,
                    )
                )
            else:
                narrowed_permissions = []

    audience_claims = build_audience_claims(
        client_id=client_id,
        roles=roles,
        permissions=narrowed_permissions,
        groups=[],
        group_ids=[],
        app_groups=app_groups,
        app_group_ids=app_group_ids,
        app_roles=app_roles,
    )
    name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email

    return UserInfoResponse(
        sub=str(user.id),
        email=user.email,
        email_verified=user.email_verified,
        name=name,
        given_name=user.first_name or "",
        family_name=user.last_name or "",
        roles=audience_claims["roles"],
        permissions=audience_claims["permissions"],
        app_groups=audience_claims["app_groups"],
        app_group_ids=audience_claims["app_group_ids"],
        app_roles=audience_claims["app_roles"],
        org_id=str(user.org_id),
    )


# ─── OIDC Discovery ──────────────────────────────────────────────────
@router.get("/.well-known/openid-configuration")
async def openid_configuration():
    """OpenID Connect Discovery document."""
    base = settings.ISSUER_URL
    return JSONResponse(
        content={
            "issuer": base,
            "authorization_endpoint": f"{base}/api/v1/authorize",
            "token_endpoint": f"{base}/api/v1/token",
            "userinfo_endpoint": f"{base}/api/v1/userinfo",
            "end_session_endpoint": f"{base}/api/v1/logout",
            "jwks_uri": f"{base}/api/v1/.well-known/jwks.json",
            "revocation_endpoint": f"{base}/api/v1/revoke",
            "introspection_endpoint": f"{base}/api/v1/introspect",
            "scopes_supported": ["openid", "profile", "email"],
            "response_types_supported": ["code"],
            "response_modes_supported": ["query"],
            "grant_types_supported": [
                "authorization_code",
                "refresh_token",
                "client_credentials",
            ],
            "code_challenge_methods_supported": ["S256"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "token_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
            ],
            "claims_supported": [
                "iss",
                "sub",
                "aud",
                "exp",
                "iat",
                "auth_time",
                "nonce",
                "at_hash",
                "email",
                "email_verified",
                "name",
                "given_name",
                "family_name",
                "org_id",
                "roles",
                "permissions",
                "groups",
            ],
            "prompt_values_supported": ["none", "login", "consent"],
        }
    )


@router.get("/.well-known/jwks.json")
async def jwks_endpoint():
    """JWKS endpoint: publishes all active public keys."""
    return JSONResponse(content=build_jwks())


# ─── POST /introspect ────────────────────────────────────────────────
@router.post("/introspect")
async def introspect_endpoint(
    request: Request,
    token: str = Form(...),
    _: None = Depends(enforce_introspect_rate_limit),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Token introspection endpoint. Requires HTTP Basic auth (client_id:client_secret)."""
    # Parse Basic auth
    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Basic "):
        raise HTTPException(
            401,
            detail={
                "error": "invalid_client",
                "error_description": "Basic authentication required",
            },
        )

    try:
        decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
        basic_client_id, basic_secret = decoded.split(":", 1)
    except Exception:
        raise HTTPException(
            401,
            detail={"error": "invalid_client", "error_description": "Invalid Basic auth header"},
        )

    # Verify client (must exist, be active, and hold a client secret)
    app = await get_application_by_client_id(db, basic_client_id)
    if not app or app.status != "active" or not app.client_secret:
        raise HTTPException(
            401,
            detail={"error": "invalid_client", "error_description": "Unknown or inactive client"},
        )

    if not verify_password(basic_secret, app.client_secret):
        raise HTTPException(
            401,
            detail={"error": "invalid_client", "error_description": "Invalid client credentials"},
        )

    # Decode token to get jti
    try:
        claims = verify_token(token)
    except JWTError:
        return JSONResponse(content={"active": False})

    jti = claims.get("jti")
    if not jti:
        return JSONResponse(content={"active": False})

    token_record = await get_token_by_jti(db, jti)
    if not token_record:
        return JSONResponse(content={"active": False})

    # Enforce strict tenant isolation: a client in Org A cannot introspect Org B tokens
    if token_record.org_id != app.org_id:
        return JSONResponse(content={"active": False})

    if token_record.revoked or token_record.expires_at < datetime.now(timezone.utc):
        return JSONResponse(content={"active": False})

    token_org = await get_organization(db, token_record.org_id)
    if not token_org or token_org.status != "active":
        return JSONResponse(content={"active": False})

    # Resolve fresh & app-narrowed RBAC (fail closed if subject user is inactive/deleted)
    sub = claims.get("sub")
    roles: list[str] = []
    permissions: list[str] = []
    app_roles: list[str] = []
    token_app = await get_application_by_client_id(db, token_record.client_id)
    if token_record.client_id != ADMIN_CONSOLE_AUDIENCE and (
        token_app is None or token_app.status != "active"
    ):
        return JSONResponse(content={"active": False})

    if sub and sub != token_record.client_id:
        try:
            sub_uuid = UUID(str(sub))
        except ValueError:
            return JSONResponse(content={"active": False})

        subject_user = await get_user(db, sub_uuid)
        if not subject_user or subject_user.status != "active":
            return JSONResponse(content={"active": False})

        roles, raw_perms = await resolve_rbac(db, subject_user.id, token_record.org_id, redis=redis)
        if subject_user.is_super_admin:
            roles = ["super_admin"]
            raw_perms = ["*"]

        if token_record.client_id != ADMIN_CONSOLE_AUDIENCE:
            user_groups = await get_user_groups(db, subject_user.id)
            access = await resolve_application_access(
                db,
                subject_user,
                token_record.client_id,
                roles,
                user_groups,
                effective_permissions=raw_perms,
            )
            if not access["access_allowed"]:
                return JSONResponse(content={"active": False})
            app_roles = access["app_roles"]
            permissions = sorted(
                await narrow_to_app_scope(
                    db,
                    raw_perms,
                    token_app.id,
                    token_app.org_id,
                    is_super_admin=subject_user.is_super_admin,
                    requested_scopes=token_record.scopes,
                )
            )
        else:
            permissions = raw_perms
    elif token_app is not None and token_app.status == "active":
        # M2M client_credentials token
        permissions = sorted(
            await narrow_to_app_scope(
                db,
                set(),
                token_app.id,
                token_app.org_id,
                is_super_admin=True,
                requested_scopes=token_record.scopes,
            )
        )
    else:
        return JSONResponse(content={"active": False})

    return JSONResponse(
        content={
            "active": True,
            "sub": claims.get("sub"),
            "org_id": str(token_record.org_id),
            "scope": " ".join(token_record.scopes),
            "roles": roles,
            "app_roles": app_roles,
            "permissions": permissions,
            "exp": claims.get("exp"),
            "client_id": token_record.client_id,
            "token_type": token_record.token_type,
        }
    )


# ─── POST /revoke (RFC 7009) ─────────────────────────────────────────
@router.post("/revoke")
async def revoke_endpoint(
    request: Request,
    token: str = Form(...),
    token_type_hint: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Token revocation endpoint (RFC 7009). Always returns 200 per spec."""
    # Authenticate client via Basic auth or form-posted credentials
    client_id_val: Optional[str] = None
    client_secret_val: Optional[str] = None

    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
            client_id_val, client_secret_val = decoded.split(":", 1)
        except Exception:
            return JSONResponse(content={})
    else:
        form_data = await request.form()
        client_id_val = form_data.get("client_id")
        client_secret_val = form_data.get("client_secret")

    if not client_id_val:
        return JSONResponse(content={})

    app = await get_application_by_client_id(db, client_id_val)
    if not app or app.status != "active":
        return JSONResponse(content={})

    if app.client_secret and not verify_password(str(client_secret_val or ""), app.client_secret):
        return JSONResponse(content={})

    # For refresh tokens (opaque JTI), look up directly
    if token_type_hint == "refresh_token" or (token_type_hint is None and len(token) < 100):
        token_record = await get_token_by_jti(db, token)
        if token_record and token_record.client_id == client_id_val and not token_record.revoked:
            await revoke_token(db, token_record.jti, reason="client_revoked")
            await write_audit_event(
                db,
                "token.revoked",
                "token",
                token_record.jti,
                org_id=token_record.org_id,
                actor_id=token_record.user_id,
                metadata={"client_id": client_id_val, "token_type": token_record.token_type},
            )
            await db.commit()
            return JSONResponse(content={})

    # For access/ID tokens (JWTs), decode to get jti
    try:
        claims = verify_token(token)
        jti = claims.get("jti")
        if jti:
            token_record = await get_token_by_jti(db, jti)
            if (
                token_record
                and token_record.client_id == client_id_val
                and not token_record.revoked
            ):
                await revoke_token(db, jti, reason="client_revoked")
                await write_audit_event(
                    db,
                    "token.revoked",
                    "token",
                    jti,
                    org_id=token_record.org_id,
                    actor_id=token_record.user_id,
                    metadata={"client_id": client_id_val, "token_type": token_record.token_type},
                )
                await db.commit()
    except JWTError:
        pass

    return JSONResponse(content={})


# ─── GET /verify-email ───────────────────────────────────────────────
@router.get("/verify-email")
async def verify_email_endpoint(
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Verify user email via HMAC-SHA256 signed token."""
    valid, result = verify_email_verification_token(token, settings.ADMIN_SECRET)

    if not valid:
        raise HTTPException(400, detail={"error": "invalid_token", "error_description": result})

    user_id = result
    user = await verify_user_email(db, UUID(user_id))
    if not user:
        raise HTTPException(
            404, detail={"error": "user_not_found", "error_description": "User not found"}
        )

    return RedirectResponse(url=f"{settings.ISSUER_URL}/login?verified=true", status_code=302)


# ─── POST /password-reset/request ────────────────────────────────────
@router.post("/password-reset/request")
async def password_reset_request(
    body: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a password reset with constant-time generic 200 response (SEC-03a)."""
    started = time.monotonic()
    direct_ip = request.client.host if request.client else None
    client_ip = extract_client_ip(request.headers, direct_ip)

    user = await get_user_by_email(db, body.email)
    await write_audit_event(
        db,
        "user.password_reset.requested",
        "user",
        str(user.id) if user else None,
        org_id=user.org_id if user else None,
        actor_id=user.id if user else None,
        metadata={
            "attempted_email": body.email,
            "ip_address": client_ip,
            "account_found": bool(user),
        },
    )

    if user and user.status == "active":
        await invalidate_active_reset_tokens(db, user.id)
        reset_token = generate_reset_token()
        token_record = PasswordResetToken(
            token=reset_token,
            user_id=user.id,
            purpose="reset",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(token_record)
        await db.flush()
        await send_password_reset_email(
            db,
            body.email,
            reset_token,
            org_id=user.org_id,
            user_id=user.id,
            deliver_immediately=False,
        )
        await db.commit()
        background_tasks.add_task(flush_email_queue_background)
    else:
        await db.commit()

    # Equalize response timing so DB writes never create an observable >50ms side-channel
    elapsed = time.monotonic() - started
    if elapsed < 0.05:
        await asyncio.sleep(0.05 - elapsed)

    return JSONResponse(content={"message": "If an account exists, a reset link has been sent."})


# ─── POST /password-reset/confirm ────────────────────────────────────
@router.post("/password-reset/confirm")
async def password_reset_confirm(
    body: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Confirm password reset with token and new password."""
    # Look up token
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token == body.token)
    )
    token_record = result.scalar_one_or_none()

    if not token_record:
        raise HTTPException(
            400, detail={"error": "invalid_token", "error_description": "Invalid reset token"}
        )

    if token_record.used:
        raise HTTPException(
            400,
            detail={
                "error": "token_used",
                "error_description": "Reset token has already been used",
            },
        )

    if token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            400, detail={"error": "token_expired", "error_description": "Reset token has expired"}
        )

    if token_record.purpose != "reset":
        raise HTTPException(
            400, detail={"error": "invalid_token", "error_description": "Token purpose mismatch"}
        )

    # Update password (validates org security policy + HIBP breach check inside update_password)
    try:
        user = await update_password(db, token_record.user_id, body.new_password)
    except ValueError as exc:
        raise HTTPException(
            400, detail={"error": "invalid_password", "error_description": str(exc)}
        )
    if not user:
        raise HTTPException(
            404, detail={"error": "user_not_found", "error_description": "User not found"}
        )

    # Mark token as used
    token_record.used = True
    token_record.used_at = datetime.now(timezone.utc)
    await db.flush()
    await invalidate_active_reset_tokens(db, token_record.user_id)

    # Revoke all existing tokens
    jtis = await get_user_token_jtis(db, token_record.user_id)
    await revoke_all_user_tokens(db, token_record.user_id, reason="password_reset")
    await revoke_all_browser_sessions_for_user(redis, str(token_record.user_id))

    # Clear Redis sessions
    for jti in jtis:
        await revoke_provider_session(db=db, redis=redis, jti=jti, reason="password_reset")

    # Audit
    await write_audit_event(
        db,
        "user.password_reset",
        "user",
        str(token_record.user_id),
        org_id=user.org_id,
        actor_id=token_record.user_id,
        metadata={"user_id": str(token_record.user_id)},
    )
    await send_notification_event(
        db=db,
        user=user,
        event_key="security.password_reset",
        title="Password reset completed",
        message="Your account password was reset successfully. If this was not you, contact support immediately.",
    )

    return JSONResponse(content={"message": "Password has been reset successfully"})


# ─── POST /password-setup/confirm ────────────────────────────────────
@router.post("/password-setup/confirm")
async def password_setup_confirm(
    body: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Complete first-time account setup with onboarding token."""
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token == body.token)
    )
    token_record = result.scalar_one_or_none()
    if not token_record:
        raise HTTPException(
            400, detail={"error": "invalid_token", "error_description": "Invalid setup token"}
        )
    if token_record.used:
        raise HTTPException(
            400,
            detail={
                "error": "token_used",
                "error_description": "Setup token has already been used",
            },
        )
    if token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            400, detail={"error": "token_expired", "error_description": "Setup token has expired"}
        )
    if token_record.purpose != "onboarding":
        raise HTTPException(
            400, detail={"error": "invalid_token", "error_description": "Token purpose mismatch"}
        )

    try:
        user = await update_password(db, token_record.user_id, body.new_password)
    except ValueError as exc:
        raise HTTPException(
            400, detail={"error": "invalid_password", "error_description": str(exc)}
        )
    if not user:
        raise HTTPException(
            404, detail={"error": "user_not_found", "error_description": "User not found"}
        )
    user.email_verified = True
    user.invitation_expires_at = None
    user.updated_at = datetime.now(timezone.utc)
    token_record.used = True
    token_record.used_at = datetime.now(timezone.utc)
    await db.flush()

    # Revoke any previously issued sessions/tokens before first real sign-in.
    jtis = await get_user_token_jtis(db, token_record.user_id)
    await revoke_all_user_tokens(db, token_record.user_id, reason="password_setup")
    await revoke_all_browser_sessions_for_user(redis, str(token_record.user_id))
    for jti in jtis:
        await revoke_provider_session(db=db, redis=redis, jti=jti, reason="password_setup")

    await write_audit_event(
        db,
        "user.password_setup.completed",
        "user",
        str(token_record.user_id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"user_id": str(user.id)},
    )
    await send_notification_event(
        db=db,
        user=user,
        event_key="account.created",
        title="Account is ready",
        message="Your account setup is complete and you can sign in to your organization dashboard.",
    )
    await send_org_admin_notification(
        db=db,
        org_id=user.org_id,
        actor_user_id=user.id,
        title="Invitation accepted",
        message=f"{user.email} completed invitation-based account setup and can now sign in.",
        event_key="account.invitation_accepted",
    )
    return JSONResponse(content={"message": "Account setup completed. You can now sign in."})
