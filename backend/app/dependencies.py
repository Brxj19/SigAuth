"""FastAPI dependencies: auth/session helpers and permission enforcement."""

from typing import Optional
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.redis_client import get_redis_pool
from app.middleware.dynamic_cors import _get_credentialed_origins, _origin_from_uri
from app.services.browser_session_service import (
    get_browser_session_with_meta,
    read_browser_session_id,
    revoke_browser_session,
    touch_browser_session,
)
from app.services.audit_service import write_audit_event
from app.services.organization_service import get_organization, is_org_limited
from app.services.permission_service import (
    get_cached_permissions,
    has_permission,
    resolve_role_names,
)
from app.services.token_service import get_token_by_jti
from app.services.user_service import get_user
from app.utils.jwt_utils import ADMIN_CONSOLE_AUDIENCE, verify_token

security = HTTPBearer(auto_error=False)

LIMITED_ORG_BLOCKED_PERMISSIONS = {
    "org.update",
    "org.users.delete",
    "org.users.reset_password",
    "org.apps.update",
    "org.apps.delete",
    "org.apps.groups.assign",
    "org.apps.groups.update",
    "org.groups.create",
    "org.groups.update",
    "org.groups.delete",
    "org.groups.members.add",
    "org.groups.members.remove",
    "org.groups.roles.assign",
    "org.groups.roles.update",
    "org.roles.create",
    "org.roles.update",
    "org.roles.delete",
}


async def get_db():
    """Provide an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_redis() -> aioredis.Redis:
    """Provide a Redis connection."""
    return await get_redis_pool()


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> dict:
    """Extract and verify the current user from the Bearer token or browser SSO cookie.

    Returns dict with: user_id, email, org_id, is_super_admin, roles, permissions, jti, claims, user
    """
    claims = {}
    jti = None
    user_id = None
    cookie_session_id = None

    if credentials:
        token = credentials.credentials
        try:
            claims = verify_token(token)
        except JWTError:
            raise HTTPException(
                status_code=401,
                detail={"error": "invalid_token", "error_description": "Invalid or expired token"},
            )

        jti = claims.get("jti")
        if jti:
            token_record = await get_token_by_jti(db, jti)
            if token_record and token_record.revoked:
                raise HTTPException(
                    status_code=401,
                    detail={"error": "token_revoked", "error_description": "Token has been revoked"},
                )

        user_id = claims.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=401,
                detail={"error": "invalid_token", "error_description": "Token missing sub claim"},
            )
    else:
        # Enforce Origin/Referer check on cookie-authenticated state-changing API requests
        # to defeat same-site cross-origin CSRF from untrusted sibling subdomains (SEC-01).
        if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            trusted_origins = _get_credentialed_origins()
            req_origin = _origin_from_uri(request.headers.get("origin"))
            ref_origin = _origin_from_uri(request.headers.get("referer"))
            effective_origin = req_origin or ref_origin
            if not effective_origin or effective_origin not in trusted_origins:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "csrf_validation_failed",
                        "error_description": "Cross-origin cookie-authenticated mutation rejected",
                    },
                )

        cookie_session_id = read_browser_session_id(request)
        request_ua = request.headers.get("user-agent", "")
        browser_session, failure_reason, failure_meta = await get_browser_session_with_meta(
            redis, cookie_session_id, user_agent=request_ua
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
                    metadata={"reason": "user_agent_mismatch"},
                )
                await db.commit()
            raise HTTPException(
                status_code=401,
                detail={"error": "unauthorized", "error_description": "Missing or invalid authorization"},
            )

        user_id = browser_session.get("user_id")
        if not user_id:
            await revoke_browser_session(redis, cookie_session_id)
            raise HTTPException(
                status_code=401,
                detail={"error": "invalid_session", "error_description": "Session is invalid"},
            )
        jti = browser_session.get("jti") or None
        claims = {
            "sub": user_id,
            "email": browser_session.get("email", ""),
            "org_id": browser_session.get("org_id", ""),
            "aud": browser_session.get("client_id", "admin-console"),
        }

    try:
        parsed_user_id = UUID(str(user_id))
    except ValueError:
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_token", "error_description": "Invalid subject identifier"},
        )

    user = await get_user(db, parsed_user_id)
    if not user:
        raise HTTPException(
            status_code=401,
            detail={"error": "user_not_found", "error_description": "User not found"},
        )

    if user.status != "active":
        if cookie_session_id:
            await revoke_browser_session(redis, cookie_session_id)
        raise HTTPException(
            status_code=403,
            detail={"error": "account_inactive", "error_description": f"Account is {user.status}"},
        )

    # Always source is_super_admin strictly from DB (never trust mutable JWT claims).
    is_super_admin = bool(getattr(user, "is_super_admin", False))

    # Enforce tenant binding for non-super-admins.
    claim_org_id = claims.get("org_id")
    if claim_org_id and not is_super_admin and str(claim_org_id) != str(user.org_id):
        raise HTTPException(
            status_code=403,
            detail={"error": "cross_tenant_forbidden", "error_description": "Token organization mismatch"},
        )

    user_org = await get_organization(db, user.org_id)
    if not is_super_admin and (not user_org or user_org.status != "active"):
        if cookie_session_id:
            await revoke_browser_session(redis, cookie_session_id)
        raise HTTPException(
            status_code=403,
            detail={
                "error": "organization_inactive",
                "error_description": "Organization is not active",
            },
        )

    if cookie_session_id:
        browser_session["user_id"] = str(user.id)
        browser_session["org_id"] = str(user.org_id)
        browser_session["email"] = user.email
        browser_session["client_id"] = claims.get("aud", "admin-console")
        browser_session["jti"] = jti or ""
        browser_session["ip_address"] = request.client.host if request.client else ""
        # Never overwrite bound user_agent / ua_hash on touch (SEC-05b)
        still_valid = await touch_browser_session(redis, cookie_session_id, browser_session)
        if not still_valid:
            raise HTTPException(
                status_code=401,
                detail={"error": "session_expired", "error_description": "Session has expired"},
            )

    return {
        "user_id": user.id,
        "email": user.email,
        "org_id": user.org_id,
        "is_super_admin": is_super_admin,
        "roles": [],
        "permissions": [],
        "jti": jti,
        "claims": claims,
        "user": user,
    }


def require_permission(*required_permissions: str):
    """Dependency factory: require the current user to have ALL specified permissions."""

    async def checker(
        request: Request,
        current_user: dict = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
        redis: aioredis.Redis = Depends(get_redis),
    ):
        # Prevent audience confusion: third-party OAuth client tokens cannot call Admin APIs.
        token_aud = str((current_user.get("claims") or {}).get("aud") or "")
        if token_aud != ADMIN_CONSOLE_AUDIENCE:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "invalid_audience",
                    "error_description": "This token audience is not authorized for admin API access",
                },
            )

        request_org_id_raw = request.path_params.get("org_id")
        try:
            request_org_id = UUID(request_org_id_raw) if request_org_id_raw else None
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "invalid_org_id",
                    "error_description": "Organization ID must be a valid UUID",
                },
            )

        if (
            request_org_id
            and not current_user["is_super_admin"]
            and request_org_id != current_user["org_id"]
        ):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "cross_tenant_forbidden",
                    "error_description": "You do not have access to this organization",
                },
            )

        if current_user["is_super_admin"]:
            current_user["roles"] = ["super_admin"]
            current_user["permissions"] = ["*"]
            current_user["effective_org_id"] = request_org_id or current_user["org_id"]
            return current_user

        user = current_user["user"]
        if not getattr(user, "email_verified", False):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "email_not_verified",
                    "error_description": "Verify your email address before accessing this resource",
                },
            )

        effective_org_id = request_org_id or current_user["org_id"]
        org = await get_organization(db, effective_org_id)
        if not org or org.status != "active":
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "organization_inactive",
                    "error_description": "Organization is not active",
                },
            )

        roles = await resolve_role_names(db, current_user["user_id"], effective_org_id)
        effective_perms = await get_cached_permissions(
            redis, db, current_user["user_id"], effective_org_id
        )

        if is_org_limited(org.settings):
            blocked = [p for p in required_permissions if p in LIMITED_ORG_BLOCKED_PERMISSIONS]
            if blocked:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "organization_verification_required",
                        "error_description": (
                            "This organization is on the free self-serve tier. "
                            "Upgrade to a paid plan to unlock this capability."
                        ),
                    },
                )

        for perm in required_permissions:
            if not has_permission(effective_perms, perm):
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "insufficient_permissions",
                        "error_description": f"Missing required permission: {perm}",
                    },
                )
        current_user["roles"] = roles
        current_user["permissions"] = sorted(effective_perms)
        current_user["effective_org_id"] = effective_org_id
        return current_user

    return checker


def require_any_permission(*allowed_permissions: str):
    """Dependency factory: require the current user to have AT LEAST ONE specified permission."""

    async def checker(
        request: Request,
        current_user: dict = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
        redis: aioredis.Redis = Depends(get_redis),
    ):
        token_aud = str((current_user.get("claims") or {}).get("aud") or "")
        if token_aud != ADMIN_CONSOLE_AUDIENCE:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "invalid_audience",
                    "error_description": "This token audience is not authorized for admin API access",
                },
            )

        request_org_id_raw = request.path_params.get("org_id")
        try:
            request_org_id = UUID(request_org_id_raw) if request_org_id_raw else None
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "invalid_org_id",
                    "error_description": "Organization ID must be a valid UUID",
                },
            )

        if (
            request_org_id
            and not current_user["is_super_admin"]
            and request_org_id != current_user["org_id"]
        ):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "cross_tenant_forbidden",
                    "error_description": "You do not have access to this organization",
                },
            )

        if current_user["is_super_admin"]:
            current_user["roles"] = ["super_admin"]
            current_user["permissions"] = ["*"]
            current_user["effective_org_id"] = request_org_id or current_user["org_id"]
            return current_user

        user = current_user["user"]
        if not getattr(user, "email_verified", False):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "email_not_verified",
                    "error_description": "Verify your email address before accessing this resource",
                },
            )

        effective_org_id = request_org_id or current_user["org_id"]
        org = await get_organization(db, effective_org_id)
        if not org or org.status != "active":
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "organization_inactive",
                    "error_description": "Organization is not active",
                },
            )

        roles = await resolve_role_names(db, current_user["user_id"], effective_org_id)
        effective_perms = await get_cached_permissions(
            redis, db, current_user["user_id"], effective_org_id
        )

        if not any(has_permission(effective_perms, perm) for perm in allowed_permissions):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "insufficient_permissions",
                    "error_description": (
                        f"Missing required permission (one of: {', '.join(allowed_permissions)})"
                    ),
                },
            )
        current_user["roles"] = roles
        current_user["permissions"] = sorted(effective_perms)
        current_user["effective_org_id"] = effective_org_id
        return current_user

    return checker


async def require_super_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Allow access only to platform-level administrators using an admin-console token."""
    token_aud = str((current_user.get("claims") or {}).get("aud") or "")
    if token_aud != ADMIN_CONSOLE_AUDIENCE:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "invalid_audience",
                "error_description": "This token audience is not authorized for platform admin access",
            },
        )
    if not current_user["is_super_admin"]:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "super_admin_required",
                "error_description": "This action requires a super admin account",
            },
        )
    current_user["roles"] = ["super_admin"]
    current_user["permissions"] = ["*"]
    current_user["effective_org_id"] = current_user["org_id"]
    return current_user
