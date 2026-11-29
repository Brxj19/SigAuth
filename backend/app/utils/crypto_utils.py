"""Crypto utilities: PKCE, HMAC-SHA256, bcrypt-12 with >72B pre-hashing, NIST password policy."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.hibp_service import is_password_breached

BCRYPT_ROUNDS = 12
BCRYPT_MAX_BYTES = 72
MAX_PASSWORD_LENGTH = 128
MIN_PASSWORD_LENGTH = 8
PREHASH_PREFIX = "bcrypt_sha256$"

def _prehash_long_password(password_bytes: bytes) -> bytes:
    """Return 44-byte ASCII base64(SHA-256(password)) safe for bcrypt (no NUL bytes)."""
    return base64.b64encode(hashlib.sha256(password_bytes).digest())


# Precomputed valid bcrypt-12 dummy hash using PREHASH_PREFIX so timing equalization
# executes full bcrypt cost-12 work for EVERY password length 0..128 (SEC-09).
DUMMY_BCRYPT_HASH: str = (
    PREHASH_PREFIX
    + bcrypt.hashpw(
        _prehash_long_password(b"vaultic-dummy-timing-equalization-secret"),
        bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
    ).decode("ascii")
)


def hash_password(password: str) -> str:
    """Hash a password with bcrypt-12.

    For passwords exceeding bcrypt's 72-byte limit (up to 128 chars), pre-hashes
    with SHA-256 and stores a domain-separated `bcrypt_sha256$` prefix to prevent
    hash-equivalence attacks while preserving 100% compatibility with existing hashes.
    """
    if not isinstance(password, str) or len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters long")

    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    if len(pw_bytes) > BCRYPT_MAX_BYTES:
        digest = _prehash_long_password(pw_bytes)
        hashed = bcrypt.hashpw(digest, salt).decode("ascii")
        return f"{PREHASH_PREFIX}{hashed}"
    return bcrypt.hashpw(pw_bytes, salt).decode("ascii")


def verify_password(plain_password: str, hashed_password: Optional[str]) -> bool:
    """Verify a plaintext password against a stored bcrypt or bcrypt_sha256$ hash."""
    if not hashed_password or not isinstance(plain_password, str):
        return False
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        return False

    pw_bytes = plain_password.encode("utf-8")
    try:
        if hashed_password.startswith(PREHASH_PREFIX):
            inner_hash = hashed_password[len(PREHASH_PREFIX) :].encode("ascii")
            digest = _prehash_long_password(pw_bytes)
            return bcrypt.checkpw(digest, inner_hash)

        # Standard legacy bcrypt hash ($2b$/$2a$): passwords > 72 bytes cannot match,
        # but still execute bcrypt.checkpw on a constant pad to avoid a ~250ms timing oracle.
        if len(pw_bytes) > BCRYPT_MAX_BYTES:
            bcrypt.checkpw(b"vaultic-timing-pad", hashed_password.encode("ascii"))
            return False
        return bcrypt.checkpw(pw_bytes, hashed_password.encode("ascii"))
    except (ValueError, TypeError):
        return False


def validate_password_policy(
    password: str,
    *,
    min_length: int = MIN_PASSWORD_LENGTH,
    require_uppercase: bool = False,
    require_number: bool = False,
    require_special: bool = False,
) -> tuple[bool, str]:
    """Validate password length (NIST SP 800-63B) and optional org policy rules."""
    effective_min = max(MIN_PASSWORD_LENGTH, min(int(min_length or MIN_PASSWORD_LENGTH), MAX_PASSWORD_LENGTH))
    if not isinstance(password, str) or len(password) < effective_min:
        return False, f"Password must be at least {effective_min} characters long"
    if len(password) > MAX_PASSWORD_LENGTH:
        return False, f"Password must be at most {MAX_PASSWORD_LENGTH} characters long"
    if require_uppercase and not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"
    if require_number and not re.search(r"\d", password):
        return False, "Password must contain at least one number"
    if require_special and not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain at least one special character"
    return True, ""


async def validate_password_policy_async(
    db: Optional[AsyncSession],
    password: str,
    org_id: Optional[UUID] = None,
) -> tuple[bool, str]:
    """Validate password against org_security_policies (if present) and HIBP breach database."""
    min_length = MIN_PASSWORD_LENGTH
    require_uppercase = False
    require_number = False
    require_special = False

    if db is not None and org_id is not None:
        from app.models.org_security_policy import OrgSecurityPolicy

        result = await db.execute(
            select(OrgSecurityPolicy).where(OrgSecurityPolicy.org_id == org_id)
        )
        policy = result.scalar_one_or_none()
        if policy is not None:
            min_length = int(policy.password_min_length or MIN_PASSWORD_LENGTH)
            require_uppercase = bool(policy.password_require_uppercase)
            require_number = bool(policy.password_require_number)
            require_special = bool(policy.password_require_special)

    valid, error = validate_password_policy(
        password,
        min_length=min_length,
        require_uppercase=require_uppercase,
        require_number=require_number,
        require_special=require_special,
    )
    if not valid:
        return False, error

    if await is_password_breached(password):
        return (
            False,
            "This password has appeared in a data breach. Choose a different password.",
        )

    return True, ""


def generate_client_id() -> str:
    """Generate a random 32-char alphanumeric client_id."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(32))


def generate_client_secret() -> str:
    """Generate a random 32-byte hex client secret."""
    return secrets.token_hex(32)


def generate_auth_code() -> str:
    """Generate a cryptographically random authorization code (32 bytes hex)."""
    return secrets.token_hex(32)


def pkce_verify(code_verifier: str, code_challenge: str) -> bool:
    """Verify PKCE: BASE64URL(SHA256(code_verifier)) == code_challenge."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    computed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return hmac.compare_digest(computed, code_challenge)


def hmac_sha256_sign(key: str, data: str) -> str:
    """Create HMAC-SHA256 signature and return base64url-encoded result."""
    sig = hmac.new(key.encode("utf-8"), data.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(sig).rstrip(b"=").decode("ascii")


def hmac_sha256_verify(key: str, data: str, signature: str) -> bool:
    """Verify HMAC-SHA256 signature using constant-time comparison."""
    expected = hmac_sha256_sign(key, data)
    return hmac.compare_digest(expected, signature)


def generate_email_verification_token(user_id: str, secret_key: str) -> str:
    """Generate email verification token: base64url(HMAC(secret, user_id:expires))."""
    expires = int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp())
    data = f"{user_id}:{expires}"
    sig = hmac_sha256_sign(secret_key, data)
    token_data = f"{data}:{sig}"
    return base64.urlsafe_b64encode(token_data.encode()).rstrip(b"=").decode("ascii")


def verify_email_verification_token(token: str, secret_key: str) -> tuple[bool, str]:
    """Verify email verification token without leaking internal exception messages."""
    try:
        padding = 4 - len(token) % 4
        if padding != 4:
            token += "=" * padding
        decoded = base64.urlsafe_b64decode(token).decode("utf-8")

        parts = decoded.rsplit(":", 2)
        if len(parts) != 3:
            return False, "Invalid token"

        user_id, expires_str, signature = parts
        data = f"{user_id}:{expires_str}"

        if not hmac_sha256_verify(secret_key, data, signature):
            return False, "Invalid token"

        expires = int(expires_str)
        if datetime.now(timezone.utc).timestamp() > expires:
            return False, "Token expired"

        return True, user_id
    except Exception:
        return False, "Invalid token"


def generate_reset_token() -> str:
    """Generate a high-entropy CSPRNG password reset / onboarding token."""
    return secrets.token_urlsafe(32)
