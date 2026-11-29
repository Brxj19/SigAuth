"""HaveIBeenPwned k-anonymity password breach checker (SEC-08).

Sends ONLY the first 5 uppercase hex characters of the password's SHA-1 hash
to the HIBP Passwords range API with `Add-Padding: true`. Never logs the
password, full SHA-1 digest, or prefix. Fails open with a warning on timeout
or network error so air-gapped or degraded environments stay available.
"""

from __future__ import annotations

import hashlib
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_MAX_HIBP_RESPONSE_BYTES = 262_144  # 256 KiB safety cap


def _parse_hibp_range_response(body: str, suffix: str) -> bool:
    """Return True if the 35-char uppercase SHA-1 suffix appears with count > 0."""
    target = suffix.upper()
    for line in body.splitlines():
        parts = line.strip().split(":", 1)
        if len(parts) != 2:
            continue
        candidate_suffix, count_str = parts[0].strip().upper(), parts[1].strip()
        if candidate_suffix == target:
            try:
                return int(count_str) > 0
            except ValueError:
                return True
    return False


async def is_password_breached(password: str) -> bool:
    """Check whether a password appears in known breaches via k-anonymity."""
    if not settings.PASSWORD_HIBP_ENABLED:
        return False

    sha1_hex = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1_hex[:5], sha1_hex[5:]
    base_url = settings.PASSWORD_HIBP_URL.rstrip("/") + "/"
    url = f"{base_url}{prefix}"

    try:
        async with httpx.AsyncClient(
            timeout=settings.PASSWORD_HIBP_TIMEOUT_SECONDS,
            follow_redirects=False,
        ) as client:
            async with client.stream(
                "GET",
                url,
                headers={
                    "Add-Padding": "true",
                    "User-Agent": "Vaultic-IdP/1.0",
                },
            ) as response:
                response.raise_for_status()
                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes():
                    remaining = _MAX_HIBP_RESPONSE_BYTES - total
                    if remaining <= 0:
                        break
                    chunks.append(chunk[:remaining])
                    total += min(len(chunk), remaining)
                body = b"".join(chunks).decode("utf-8", errors="ignore")
                return _parse_hibp_range_response(body, suffix)
    except Exception as exc:
        logger.warning(
            "HIBP password breach check unavailable (failing open): %s",
            type(exc).__name__,
        )
        return False
