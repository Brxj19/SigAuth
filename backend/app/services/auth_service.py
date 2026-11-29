"""Auth service: login logic, lockout, RBAC resolution, token issuance."""

import hashlib
import uuid as _uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User
from app.services.application_service import (
    get_application_by_client_id,
    list_application_groups,
    list_application_role_mappings,
)
from app.services.audit_service import write_audit_event
from app.services.notification_service import (
    send_admin_activity_notification,
    send_notification_event,
)
from app.services.organization_service import get_organization
from app.services.permission_service import has_permission, narrow_to_app_scope, resolve_role_ids
from app.services.security_events import log_login_success
from app.services.session_service import register_provider_session
from app.services.token_service import issue_access_token, issue_id_token, issue_refresh_token
from app.services.user_service import get_user_by_email, get_user_groups, resolve_rbac
from app.utils.crypto_utils import DUMMY_BCRYPT_HASH, verify_password
from app.utils.jwt_utils import ADMIN_CONSOLE_AUDIENCE, compute_at_hash

MAX_LOGIN_FAILURES = 5
LOCKOUT_TTL = 900  # 15 minutes


def derive_app_roles(
    user_role_ids: set[UUID],
    app_group_ids: set[UUID],
    role_mappings: Optional[list[dict[str, Any]]] = None,
) -> list[str]:
    """Derive app-scoped roles from explicit UUID-FK application role mappings only."""
    configured_mappings = role_mappings or []
    mapped_roles: set[str] = set()
    for mapping in configured_mappings:
        app_role = str(mapping.get("app_role", "")).lower().strip()
        if not app_role:
            continue
        source_group_id = mapping.get("source_group_id")
        source_role_id = mapping.get("source_role_id")
        if source_group_id is not None and source_group_id in app_group_ids:
            mapped_roles.add(app_role)
        if source_role_id is not None and source_role_id in user_role_ids:
            mapped_roles.add(app_role)
    return sorted(mapped_roles)


def _is_app_admin(
    user: User,
    global_roles: list[str],
    effective_permissions: Optional[list[str]] = None,
) -> bool:
    if user.is_super_admin:
        return True
    if effective_permissions is not None:
        return bool(
            has_permission(effective_permissions, "org.apps.update")
            and has_permission(effective_permissions, "org.apps.groups.assign")
        )
    normalized_roles = {str(role).lower() for role in (global_roles or [])}
    return bool("org:admin" in normalized_roles or "super_admin" in normalized_roles)


async def resolve_application_access(
    db: AsyncSession,
    user: User,
    client_id: str,
    global_roles: list[str],
    user_groups: list[dict[str, Any]],
    effective_permissions: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Resolve app assignment and app roles for a user against a client application.

    Rules:
    - application must exist and have status == "active"
    - tenant isolation: non-super-admins can only access apps in their own org
    - super admins and org/app admins (with effective app-management permissions) may access any active application in their organization
    - regular users must belong to at least one group assigned to the application
    - app role derivation matches UUID FKs (including inherited parent role UUIDs)
    - applications that require explicit role mappings will block sign-in until one mapping matches
    """
    app_group_assignments: list[dict[str, Any]] = []
    role_mappings: list[dict[str, Any]] = []
    app = await get_application_by_client_id(db, client_id)

    if not app or app.status != "active":
        return {
            "app": app,
            "app_group_assignments": [],
            "authorized_app_groups": [],
            "role_mappings": [],
            "app_roles": [],
            "access_allowed": False,
            "access_error": "Application not found" if not app else "Application is not active",
            "admin_bypass": False,
        }

    if app.org_id != user.org_id and not user.is_super_admin:
        return {
            "app": app,
            "app_group_assignments": [],
            "authorized_app_groups": [],
            "role_mappings": [],
            "app_roles": [],
            "access_allowed": False,
            "access_error": "You do not have access to applications in this organization",
            "admin_bypass": False,
        }

    assigned_groups = await list_application_groups(db, app.id)
    app_group_assignments = [
        {"id": group.id, "name": group.name, "description": group.description}
        for group in assigned_groups
    ]
    configured_mappings = await list_application_role_mappings(db, app.id)
    role_mappings = [
        {
            "source_group_id": mapping.source_group_id,
            "source_role_id": mapping.source_role_id,
            "app_role": mapping.app_role,
        }
        for mapping in configured_mappings
    ]

    user_group_ids = {group["id"] for group in user_groups}
    authorized_app_groups = [
        group for group in app_group_assignments if group["id"] in user_group_ids
    ]
    authorized_app_group_ids = {group["id"] for group in authorized_app_groups}
    user_effective_role_ids = await resolve_role_ids(db, user.id, user.org_id)

    app_roles = derive_app_roles(
        user_effective_role_ids,
        authorized_app_group_ids,
        role_mappings,
    )

    is_admin = _is_app_admin(user, global_roles, effective_permissions)
    if is_admin:
        return {
            "app": app,
            "app_group_assignments": app_group_assignments,
            "authorized_app_groups": authorized_app_groups,
            "role_mappings": role_mappings,
            "app_roles": app_roles,
            "access_allowed": True,
            "access_error": None,
            "admin_bypass": True,
        }

    if not app_group_assignments:
        return {
            "app": app,
            "app_group_assignments": app_group_assignments,
            "authorized_app_groups": authorized_app_groups,
            "role_mappings": role_mappings,
            "app_roles": app_roles,
            "access_allowed": False,
            "access_error": "This application is not assigned to any groups yet. Ask your organization admin to configure access.",
            "admin_bypass": False,
        }

    if not authorized_app_groups:
        return {
            "app": app,
            "app_group_assignments": app_group_assignments,
            "authorized_app_groups": authorized_app_groups,
            "role_mappings": role_mappings,
            "app_roles": app_roles,
            "access_allowed": False,
            "access_error": "You are not assigned to any groups authorized for this application",
            "admin_bypass": False,
        }

    if bool(app and getattr(app, "require_explicit_role_mappings", False)) and not app_roles:
        return {
            "app": app,
            "app_group_assignments": app_group_assignments,
            "authorized_app_groups": authorized_app_groups,
            "role_mappings": role_mappings,
            "app_roles": app_roles,
            "access_allowed": False,
            "access_error": "This application requires explicit app role mappings. Ask your organization admin to configure a matching application role mapping for your assigned group or role.",
            "admin_bypass": False,
        }

    return {
        "app": app,
        "app_group_assignments": app_group_assignments,
        "authorized_app_groups": authorized_app_groups,
        "role_mappings": role_mappings,
        "app_roles": app_roles,
        "access_allowed": True,
        "access_error": None,
        "admin_bypass": False,
    }


async def login(
    db: AsyncSession,
    redis: aioredis.Redis,
    email: str,
    password: str,
    ip_address: str = "",
    user_agent: str = "",
    client_id: str = "admin-console",
) -> dict[str, Any]:
    """Authenticate user and return tokens."""
    user = await authenticate_primary_credentials(
        db=db,
        redis=redis,
        email=email,
        password=password,
        ip_address=ip_address,
        user_agent=user_agent,
        client_id=client_id,
    )
    return await issue_login_success(
        db=db,
        redis=redis,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        client_id=client_id,
    )


async def authenticate_primary_credentials(
    db: AsyncSession,
    redis: aioredis.Redis,
    email: str,
    password: str,
    ip_address: str = "",
    user_agent: str = "",
    client_id: str = "admin-console",
) -> User:
    """Validate email/password with timing equalization and no pre-auth status oracle."""
    from sqlalchemy import select

    from app.models.org_security_policy import OrgSecurityPolicy

    user = await get_user_by_email(db, email)
    if not user or not user.password_hash:
        # Constant-time dummy bcrypt compare equalizes response latency for unknown emails (SEC-09)
        verify_password(password, DUMMY_BCRYPT_HASH)
        await write_audit_event(
            db,
            "user.login.failure",
            "user",
            None,
            metadata={"ip_address": ip_address, "attempted_email": email},
        )
        await db.commit()
        raise AuthError("invalid_credentials", "Invalid email or password", 401)

    # Resolve org lockout policy
    max_failures = MAX_LOGIN_FAILURES
    lockout_ttl = LOCKOUT_TTL
    policy_res = await db.execute(
        select(OrgSecurityPolicy).where(OrgSecurityPolicy.org_id == user.org_id)
    )
    policy = policy_res.scalar_one_or_none()
    if policy is not None:
        max_failures = max(1, int(policy.max_failed_login_attempts or MAX_LOGIN_FAILURES))
        lockout_ttl = max(60, int(policy.lockout_duration_seconds or LOCKOUT_TTL))

    # Enforce active lockout without leaking account existence pre-authentication:
    # always run dummy bcrypt and return the same generic 401 invalid_credentials (SEC-03/SEC-09).
    lockout_key = f"login_fail:{user.id}"
    fail_count_raw = await redis.get(lockout_key)
    if user.status == "locked" or (fail_count_raw and int(fail_count_raw) >= max_failures):
        verify_password(password, DUMMY_BCRYPT_HASH)
        await write_audit_event(
            db,
            "user.login.locked_attempt",
            "user",
            str(user.id),
            org_id=user.org_id,
            actor_id=user.id,
            metadata={"ip_address": ip_address, "attempted_email": email},
        )
        await db.commit()
        raise AuthError("invalid_credentials", "Invalid email or password", 401)

    # Verify password BEFORE checking suspended/unverified/expired/org status so attackers
    # cannot enumerate account state without knowing the password (SEC-03 / SEC-09).
    if not verify_password(password, user.password_hash):
        pipe = redis.pipeline()
        await pipe.incr(lockout_key)
        await pipe.expire(lockout_key, lockout_ttl)
        results = await pipe.execute()
        current_fails = int(results[0]) if results and results[0] is not None else 1

        await write_audit_event(
            db,
            "user.login.failure",
            "user",
            str(user.id),
            org_id=user.org_id,
            actor_id=user.id,
            metadata={
                "ip_address": ip_address,
                "attempted_email": email,
                "failed_attempts": current_fails,
            },
        )

        # Notify admins ONLY when lockout threshold is reached (DECISIONS.md SEC-03/SEC-10)
        if current_fails == max_failures:
            await write_audit_event(
                db,
                "user.account.locked",
                "user",
                str(user.id),
                org_id=user.org_id,
                actor_id=user.id,
                metadata={"ip_address": ip_address, "lockout_seconds": lockout_ttl},
            )
            await send_admin_activity_notification(
                db=db,
                org_id=user.org_id,
                actor_user_id=user.id,
                title="Account locked after failed sign-ins",
                message=(
                    f"Account {email} was temporarily locked after {current_fails} "
                    f"consecutive failed sign-in attempts from IP {ip_address or 'unknown'}."
                ),
                event_key="security.login_failure",
            )
        await db.commit()
        raise AuthError("invalid_credentials", "Invalid email or password", 401)

    # Password verified — now enforce org & account lifecycle states
    org = await get_organization(db, user.org_id)
    if not org or org.status != "active":
        raise AuthError(
            "account_unavailable", "Your organization is no longer available for sign-in.", 403
        )

    if user.status == "suspended":
        raise AuthError("account_suspended", "Account is suspended", 423)

    if user.password_reset_required:
        raise AuthError(
            "password_reset_required",
            "An administrator reset your password. Complete the password reset email flow before signing in again.",
            403,
        )

    if user.must_change_password:
        raise AuthError(
            "password_setup_required",
            "You must complete password setup before signing in. Check your invitation email.",
            403,
        )

    org_settings = org.settings if isinstance(org.settings, dict) else {}
    require_email_verification = (
        bool(policy.require_email_verification)
        if policy is not None
        else bool(org_settings.get("require_email_verification"))
    )
    if require_email_verification and not user.email_verified:
        raise AuthError(
            "email_verification_required",
            "Verify your email address before signing in. Enter the 6-digit code sent to your inbox.",
            403,
        )

    if user.password_expires_at and user.password_expires_at < datetime.now(timezone.utc):
        grace_until = user.password_expires_at + timedelta(days=settings.PASSWORD_EXPIRY_GRACE_DAYS)
        if datetime.now(timezone.utc) > grace_until:
            raise AuthError(
                "password_expired_hard",
                "Your password expired and the grace period has ended. Reset your password to continue.",
                403,
            )
        raise AuthError(
            "password_expired",
            f"Your password has expired. Reset it before {grace_until.isoformat()} to continue.",
            403,
        )

    # Success: clear lockout
    await redis.delete(lockout_key)
    return user


async def issue_login_success(
    db: AsyncSession,
    redis: aioredis.Redis,
    user: User,
    ip_address: str = "",
    user_agent: str = "",
    client_id: str = "admin-console",
) -> dict[str, Any]:
    """Issue tokens and create a full admin-console session after successful auth."""
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()

    # Resolve RBAC
    roles, permissions = await resolve_rbac(db, user.id, user.org_id)
    if user.is_super_admin:
        roles = ["super_admin"]
        permissions = ["*"]
    user_groups = await get_user_groups(db, user.id)
    app_roles = ["app:admin"] if (user.is_super_admin or "org:admin" in roles) else []

    # Build user name
    name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email

    # Issue ID Token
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
        permissions=permissions,
        groups=[group["name"] for group in user_groups],
        group_ids=[str(group["id"]) for group in user_groups],
        app_groups=[],
        app_group_ids=[],
        app_roles=app_roles,
        scopes=["openid", "profile", "email"],
    )

    await register_provider_session(
        db=db,
        redis=redis,
        jti=jti,
        user_id=str(user.id),
        client_id=client_id,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_in=expires_in,
    )

    browser_fingerprint = hashlib.sha256(f"{client_id}|{user_agent}".encode("utf-8")).hexdigest()
    known_browser_key = f"known_browsers:{user.id}"
    already_known = bool(await redis.sismember(known_browser_key, browser_fingerprint))
    if not already_known:
        known_count = int(await redis.scard(known_browser_key) or 0)
        await redis.sadd(known_browser_key, browser_fingerprint)
        if known_count > 0:
            await send_notification_event(
                db=db,
                user=user,
                event_key="security.new_browser_login",
                title="New browser sign-in detected",
                message=f"A new browser or device signed in to your account from IP {ip_address or 'unknown'}.",
            )

    # Audit event
    await write_audit_event(
        db,
        "user.login.success",
        "user",
        str(user.id),
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"ip_address": ip_address, "user_agent": user_agent, "client_id": client_id},
    )

    result = {
        "id_token": id_token_str,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "session_jti": jti,
    }

    return result


async def authorize_and_issue_tokens(
    db: AsyncSession,
    redis: aioredis.Redis,
    user: User,
    client_id: str,
    scopes: list[str],
    nonce: Optional[str] = None,
    id_token_lifetime: Optional[int] = None,
    access_token_lifetime: Optional[int] = None,
    refresh_token_enabled: bool = False,
    ip_address: str = "",
    user_agent: str = "",
) -> dict[str, Any]:
    """Issue ID Token (always), Access Token (if enabled), Refresh Token (if enabled).

    Used after authorization code exchange.
    """
    roles, permissions = await resolve_rbac(db, user.id, user.org_id, redis=redis)
    if user.is_super_admin:
        roles = ["super_admin"]
        permissions = ["*"]
    name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email
    user_groups = await get_user_groups(db, user.id)
    access = await resolve_application_access(
        db, user, client_id, roles, user_groups, effective_permissions=permissions
    )
    authorized_app_groups = access["authorized_app_groups"]
    app_roles = access["app_roles"]
    if not access["access_allowed"]:
        raise AuthError("access_denied", access["access_error"], 403)

    app = access.get("app")
    if client_id != ADMIN_CONSOLE_AUDIENCE and app is not None:
        token_permissions = sorted(
            await narrow_to_app_scope(
                db,
                permissions,
                app.id,
                app.org_id,
                is_super_admin=user.is_super_admin,
                requested_scopes=scopes,
            )
        )
    else:
        token_permissions = permissions

    auth_time_value = int(datetime.now(timezone.utc).timestamp())
    family_id = _uuid.uuid4()

    # Access Token first (need it for at_hash in ID token)
    at_hash_value: Optional[str] = None
    if settings.ACCESS_TOKENS_ENABLED:
        at_str, at_jti, at_exp = await issue_access_token(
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
            scopes=scopes,
            roles=roles,
            permissions=token_permissions,
            groups=[group["name"] for group in user_groups],
            group_ids=[str(group["id"]) for group in user_groups],
            app_groups=[group["name"] for group in authorized_app_groups],
            app_group_ids=[str(group["id"]) for group in authorized_app_groups],
            app_roles=app_roles,
            lifetime=access_token_lifetime,
            family_id=family_id,
        )
        at_hash_value = compute_at_hash(at_str)

    # ID Token (always, with at_hash and auth_time per OIDC Core)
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
        scopes=scopes,
        nonce=nonce,
        at_hash=at_hash_value,
        auth_time=auth_time_value,
        lifetime=id_token_lifetime,
        family_id=family_id,
    )

    await register_provider_session(
        db=db,
        redis=redis,
        jti=jti,
        user_id=str(user.id),
        client_id=client_id,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_in=expires_in,
    )

    # Audit
    await write_audit_event(
        db,
        "id_token.issued",
        "token",
        jti,
        org_id=user.org_id,
        actor_id=user.id,
        metadata={"jti": jti, "client_id": client_id, "scopes": scopes},
    )
    log_login_success(
        user_id=user.id,
        email=user.email,
        org_id=user.org_id,
        client_id=client_id,
    )

    result: dict[str, Any] = {
        "id_token": id_token_str,
        "token_type": "Bearer",
        "expires_in": expires_in,
    }

    if settings.ACCESS_TOKENS_ENABLED:
        result["access_token"] = at_str

    # Refresh Token (if enabled)
    if settings.REFRESH_TOKENS_ENABLED and refresh_token_enabled:
        rt = await issue_refresh_token(
            db=db,
            user_id=user.id,
            org_id=user.org_id,
            client_id=client_id,
            scopes=scopes,
            family_id=family_id,
        )
        result["refresh_token"] = rt

    return result


class AuthError(Exception):
    """Authentication error with error code, message, and HTTP status."""

    def __init__(self, error: str, description: str, status_code: int = 401):
        self.error = error
        self.description = description
        self.status_code = status_code
        super().__init__(description)
