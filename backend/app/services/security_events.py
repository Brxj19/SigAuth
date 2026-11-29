"""Structured security event logging (OBS-02).

All security-sensitive events are logged through this module to ensure
consistent structure. NEVER log passwords, full tokens, MFA secrets,
signing keys, or client secrets.
"""

from typing import Optional
from uuid import UUID

from app.logging_config import get_logger

logger = get_logger("security.events")


def log_login_success(
    *,
    user_id: UUID,
    email: str,
    org_id: UUID,
    client_id: str,
    method: str = "password",
) -> None:
    logger.info(
        "login_success",
        user_id=str(user_id),
        email=email,
        org_id=str(org_id),
        client_id=client_id,
        method=method,
    )


def log_login_failure(
    *,
    email: str,
    reason: str,
    client_id: Optional[str] = None,
) -> None:
    logger.warning(
        "login_failure",
        email=email,
        reason=reason,
        client_id=client_id,
    )


def log_token_issued(
    *,
    user_id: UUID,
    token_type: str,
    client_id: str,
    jti: str,
    family_id: Optional[UUID] = None,
) -> None:
    logger.info(
        "token_issued",
        user_id=str(user_id),
        token_type=token_type,
        client_id=client_id,
        jti=jti,
        family_id=str(family_id) if family_id else None,
    )


def log_token_revoked(
    *,
    jti: str,
    reason: str,
    user_id: Optional[UUID] = None,
) -> None:
    logger.info(
        "token_revoked",
        jti=jti,
        reason=reason,
        user_id=str(user_id) if user_id else None,
    )


def log_token_family_revoked(
    *,
    user_id: UUID,
    client_id: str,
    reason: str,
    count: int,
) -> None:
    logger.warning(
        "token_family_revoked",
        user_id=str(user_id),
        client_id=client_id,
        reason=reason,
        tokens_revoked=count,
    )


def log_mfa_success(*, user_id: UUID, method: str = "totp") -> None:
    logger.info("mfa_success", user_id=str(user_id), method=method)


def log_mfa_failure(*, user_id: UUID, method: str = "totp") -> None:
    logger.warning("mfa_failure", user_id=str(user_id), method=method)


def log_consent_granted(
    *,
    user_id: UUID,
    application_id: UUID,
    scopes: list[str],
) -> None:
    logger.info(
        "consent_granted",
        user_id=str(user_id),
        application_id=str(application_id),
        scopes=scopes,
    )


def log_consent_denied(
    *,
    user_id: UUID,
    application_id: UUID,
) -> None:
    logger.info(
        "consent_denied",
        user_id=str(user_id),
        application_id=str(application_id),
    )


def log_password_changed(*, user_id: UUID, forced: bool = False) -> None:
    logger.info(
        "password_changed",
        user_id=str(user_id),
        forced=forced,
    )


def log_auth_code_reuse(*, user_id: UUID, client_id: str) -> None:
    logger.warning(
        "auth_code_reuse_detected",
        user_id=str(user_id),
        client_id=client_id,
    )


def log_refresh_token_reuse(*, user_id: UUID, client_id: str, jti: str) -> None:
    logger.warning(
        "refresh_token_reuse_detected",
        user_id=str(user_id),
        client_id=client_id,
        jti=jti,
    )


def log_session_created(*, user_id: UUID, org_id: UUID) -> None:
    logger.info(
        "session_created",
        user_id=str(user_id),
        org_id=str(org_id),
    )


def log_session_terminated(
    *,
    user_id: UUID,
    reason: str = "logout",
) -> None:
    logger.info(
        "session_terminated",
        user_id=str(user_id),
        reason=reason,
    )
