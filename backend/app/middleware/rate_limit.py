"""Atomic Redis sliding-window rate limiter middleware & FastAPI dependencies (SEC-04)."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import logging
import math
import secrets
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import unquote

from fastapi import Form, HTTPException, Request
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from app.config import settings
from app.redis_client import get_redis_pool

logger = logging.getLogger(__name__)

# Exact (HTTP_METHOD, PATH) IP-based rate limit rules (SEC-04)
EXACT_IP_RATE_LIMIT_RULES: dict[tuple[str, str], tuple[int, int]] = {
    ("POST", "/api/v1/login"): (10, 60),
    ("POST", "/api/v1/authorize/submit"): (10, 60),
    ("POST", "/api/v1/authorize/mfa-submit"): (10, 60),
    ("POST", "/api/v1/login/mfa/verify"): (10, 60),
    ("POST", "/api/v1/signup/organization"): (5, 60),
    ("POST", "/api/v1/signup/organization/verify-email-otp"): (10, 60),
    ("POST", "/api/v1/signup/organization/resend-email-otp"): (3, 60),
    ("POST", "/api/v1/password-reset/request"): (5, 60),
    ("POST", "/api/v1/password-reset/confirm"): (10, 60),
    ("POST", "/api/v1/password-setup/confirm"): (10, 60),
    ("GET", "/api/v1/verify-email"): (10, 60),
}

# Routes whose primary rate limits are enforced by identity-keyed FastAPI dependencies
# (excluded from the global 200/IP middleware charge so shared NAT gateways don't double-charge).
DEPENDENCY_RATE_LIMITED_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("POST", "/api/v1/token"),
        ("POST", "/api/v1/introspect"),
        ("GET", "/api/v1/userinfo"),
    }
)

# Global API fallback rate limit per IP (SEC-04)
GLOBAL_API_MAX_REQUESTS = 200
GLOBAL_API_WINDOW_SECONDS = 60

# Identity-keyed dependency limits (SEC-04)
TOKEN_CLIENT_MAX_REQUESTS = 100
TOKEN_CLIENT_WINDOW_SECONDS = 60
INTROSPECT_CLIENT_MAX_REQUESTS = 200
INTROSPECT_CLIENT_WINDOW_SECONDS = 60
USERINFO_USER_MAX_REQUESTS = 60
USERINFO_USER_WINDOW_SECONDS = 60

# Atomic sliding-window Lua script:
# - Prunes entries older than (now - window)
# - Checks count BEFORE inserting so rejected 429 retries never extend lockouts
# - Uses unique member values to prevent concurrent timestamp collisions
# - Returns math.ceil(reset_at) so Redis RESP2 integer conversion never floors early
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local max_requests = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local current = redis.call('ZCARD', key)

if current >= max_requests then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local reset_at = now + window
    if oldest and oldest[2] then
        reset_at = tonumber(oldest[2]) + window
    end
    return {0, 0, math.ceil(reset_at)}
end

redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, math.ceil(window))
local remaining = max_requests - (current + 1)
local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
local reset_at = now + window
if oldest and oldest[2] then
    reset_at = tonumber(oldest[2]) + window
end
return {1, remaining, math.ceil(reset_at)}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_epoch: int
    retry_after: int


def build_rate_limit_headers(result: RateLimitResult) -> dict[str, str]:
    """Return standard X-RateLimit-* headers (plus Retry-After when blocked)."""
    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(max(result.remaining, 0)),
        "X-RateLimit-Reset": str(result.reset_epoch),
    }
    if not result.allowed:
        headers["Retry-After"] = str(max(result.retry_after, 1))
    return headers


def _ip_in_trusted_proxies(ip_str: str, trusted_entries: set[str]) -> bool:
    if ip_str in trusted_entries:
        return True
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    for entry in trusted_entries:
        if "/" in entry:
            try:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            except ValueError:
                continue
    return False


def extract_client_ip(headers: Headers | dict, direct_ip: Optional[str]) -> str:
    """Resolve client IP safely without trusting spoofable X-Forwarded-For headers.

    Reads ALL `X-Forwarded-For` header lines (preventing duplicate-header spoofing)
    and only honors them when the direct peer IP matches `TRUSTED_PROXIES`.
    """
    peer_ip = (direct_ip or "unknown").strip() or "unknown"
    trusted = settings.trusted_proxies_set
    if not trusted or not _ip_in_trusted_proxies(peer_ip, trusted):
        return peer_ip

    xff = ""
    if hasattr(headers, "getlist"):
        xff = ", ".join(headers.getlist("x-forwarded-for"))
    elif isinstance(headers, dict):
        values = [str(v) for k, v in headers.items() if k.lower() == "x-forwarded-for"]
        xff = ", ".join(values)
    else:
        xff = headers.get("x-forwarded-for", "")

    if not xff:
        return peer_ip

    hops = [part.strip() for part in xff.split(",") if part.strip()]
    for hop in reversed(hops):
        if not _ip_in_trusted_proxies(hop, trusted):
            return hop
    return hops[0] if hops else peer_ip


def extract_basic_auth_credentials(auth_header: str) -> tuple[Optional[str], Optional[str]]:
    """Extract (client_id, client_secret) from an HTTP Basic header (RFC 6749 §2.3.1)."""
    if not auth_header or not auth_header.startswith("Basic "):
        return None, None
    try:
        decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
        raw_client_id, raw_secret = decoded.split(":", 1)
        client_id = unquote(raw_client_id).strip()
        client_secret = unquote(raw_secret)
        return (client_id or None), (client_secret or None)
    except Exception:
        return None, None


def extract_basic_auth_client_id(auth_header: str) -> Optional[str]:
    """Extract client_id from an HTTP Basic Authorization header (RFC 6749 §2.3.1)."""
    client_id, _ = extract_basic_auth_credentials(auth_header)
    return client_id


def _hash_key_part(value: str) -> str:
    """Bound untrusted identifier length before interpolating into a Redis key."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


async def check_sliding_window_rate_limit(
    redis,
    redis_key: str,
    max_requests: int,
    window: int,
    *,
    now: Optional[float] = None,
) -> RateLimitResult:
    """Atomically evaluate and record a sliding-window rate limit check."""
    now_ts = time.time() if now is None else float(now)
    member = f"{now_ts:.6f}:{secrets.token_hex(4)}"

    try:
        if hasattr(redis, "eval"):
            raw = await redis.eval(
                _SLIDING_WINDOW_LUA,
                1,
                redis_key,
                str(now_ts),
                str(window),
                str(max_requests),
                member,
            )
            allowed = bool(int(raw[0]))
            remaining = max(int(raw[1]), 0)
            reset_float = float(raw[2])
        else:
            # Fallback for lightweight in-memory test doubles without Lua eval
            await redis.zremrangebyscore(redis_key, 0, now_ts - window)
            current = int(await redis.zcard(redis_key))
            if current >= max_requests:
                oldest = await redis.zrange(redis_key, 0, 0, withscores=True)
                reset_float = (float(oldest[0][1]) + window) if oldest else (now_ts + window)
                allowed = False
                remaining = 0
            else:
                await redis.zadd(redis_key, {member: now_ts})
                await redis.expire(redis_key, int(math.ceil(window)))
                oldest = await redis.zrange(redis_key, 0, 0, withscores=True)
                reset_float = (float(oldest[0][1]) + window) if oldest else (now_ts + window)
                allowed = True
                remaining = max(max_requests - (current + 1), 0)

        reset_epoch = int(math.ceil(reset_float))
        retry_after = max(int(math.ceil(reset_float - now_ts)), 1)
        return RateLimitResult(
            allowed=allowed,
            limit=max_requests,
            remaining=remaining,
            reset_epoch=reset_epoch,
            retry_after=retry_after,
        )
    except Exception as exc:
        logger.warning(
            "Rate limiter Redis operation failed (key=%s, fail_closed=%s): %s",
            redis_key,
            settings.RATE_LIMIT_FAIL_CLOSED,
            type(exc).__name__,
        )
        if settings.RATE_LIMIT_FAIL_CLOSED:
            return RateLimitResult(
                allowed=False,
                limit=max_requests,
                remaining=0,
                reset_epoch=int(math.ceil(now_ts + window)),
                retry_after=window,
            )
        return RateLimitResult(
            allowed=True,
            limit=max_requests,
            remaining=max_requests,
            reset_epoch=int(math.ceil(now_ts + window)),
            retry_after=0,
        )


async def _enforce_dependency_limit(
    request: Request,
    *,
    bucket: str,
    identifier: str,
    max_requests: int,
    window: int,
) -> None:
    """Shared FastAPI dependency helper that enforces a limit and records headers."""
    if not settings.RATE_LIMIT_ENABLED:
        return

    try:
        redis = await get_redis_pool()
    except Exception as exc:
        logger.warning("Rate limiter Redis unavailable for %s: %s", bucket, type(exc).__name__)
        if settings.RATE_LIMIT_FAIL_CLOSED:
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "rate_limit_exceeded",
                    "error_description": "Rate limit service temporarily unavailable.",
                },
                headers={"Retry-After": str(window)},
            )
        return

    redis_key = f"vaultic:rate_limit:{bucket}:{identifier}"
    result = await check_sliding_window_rate_limit(redis, redis_key, max_requests, window)
    headers = build_rate_limit_headers(result)
    request.state.rate_limit_headers = headers

    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "rate_limit_exceeded",
                "error_description": (
                    f"Rate limit exceeded. Max {max_requests} requests per {window} seconds."
                ),
            },
            headers=headers,
        )


async def enforce_token_rate_limit(
    request: Request,
    client_id: Optional[str] = Form(None),
) -> None:
    """Rate-limit POST /api/v1/token by (client_id, ip) so remote attackers cannot DoS another client."""
    direct_ip = request.client.host if request.client else None
    client_ip = extract_client_ip(request.headers, direct_ip)
    basic_client_id = extract_basic_auth_client_id(request.headers.get("authorization", ""))
    resolved_client_id = basic_client_id or (client_id or "").strip()
    if resolved_client_id:
        identifier = f"client:{_hash_key_part(resolved_client_id)}:ip:{client_ip}"
    else:
        identifier = f"ip:{client_ip}"

    await _enforce_dependency_limit(
        request,
        bucket="token",
        identifier=identifier,
        max_requests=TOKEN_CLIENT_MAX_REQUESTS,
        window=TOKEN_CLIENT_WINDOW_SECONDS,
    )


async def enforce_introspect_rate_limit(request: Request) -> None:
    """Rate-limit POST /api/v1/introspect by (Basic-auth client_id, ip) to prevent cross-client DoS."""
    direct_ip = request.client.host if request.client else None
    client_ip = extract_client_ip(request.headers, direct_ip)
    basic_client_id = extract_basic_auth_client_id(request.headers.get("authorization", ""))
    if basic_client_id:
        identifier = f"client:{_hash_key_part(basic_client_id)}:ip:{client_ip}"
    else:
        identifier = f"ip:{client_ip}"

    await _enforce_dependency_limit(
        request,
        bucket="introspect",
        identifier=identifier,
        max_requests=INTROSPECT_CLIENT_MAX_REQUESTS,
        window=INTROSPECT_CLIENT_WINDOW_SECONDS,
    )


async def enforce_userinfo_rate_limit(
    request: Request,
    current_user: dict,
) -> None:
    """Rate-limit GET /api/v1/userinfo by verified user_id."""
    user_id = str(current_user.get("user_id") or "")
    if user_id:
        identifier = f"user:{user_id}"
    else:
        direct_ip = request.client.host if request.client else None
        identifier = f"ip:{extract_client_ip(request.headers, direct_ip)}"

    await _enforce_dependency_limit(
        request,
        bucket="userinfo",
        identifier=identifier,
        max_requests=USERINFO_USER_MAX_REQUESTS,
        window=USERINFO_USER_WINDOW_SECONDS,
    )


class RateLimitMiddleware:
    """Pure ASGI Redis sliding-window rate limiter (IP rules + global API fallback)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not settings.RATE_LIMIT_ENABLED:
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method", "GET")).upper()
        if method == "OPTIONS":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        headers = Headers(scope=scope)
        client = scope.get("client")
        direct_ip = client[0] if client else None
        client_ip = extract_client_ip(headers, direct_ip)

        exact_rule = EXACT_IP_RATE_LIMIT_RULES.get((method, path))
        is_dep_limited = (method, path) in DEPENDENCY_RATE_LIMITED_ROUTES
        is_api_path = path.startswith("/api/v1/")

        if exact_rule is None and not is_api_path:
            await self.app(scope, receive, send)
            return

        rl_headers: dict[str, str] = {}
        # Identity-keyed dependency routes (/token, /introspect, /userinfo) skip the global
        # 200/IP charge to avoid double-charging shared NAT gateways; send_wrapper still
        # propagates their dependency-computed X-RateLimit-* headers.
        if not is_dep_limited:
            try:
                redis = await get_redis_pool()
            except Exception as exc:
                logger.warning("RateLimitMiddleware Redis pool unavailable: %s", type(exc).__name__)
                if settings.RATE_LIMIT_FAIL_CLOSED:
                    response = JSONResponse(
                        status_code=429,
                        content={
                            "error": "rate_limit_exceeded",
                            "error_description": "Rate limit service temporarily unavailable.",
                        },
                        headers={"Retry-After": "60"},
                    )
                    await response(scope, receive, send)
                    return
                await self.app(scope, receive, send)
                return

            if exact_rule is not None:
                max_requests, window = exact_rule
                redis_key = f"vaultic:rate_limit:{method}:{path}:ip:{client_ip}"
            else:
                max_requests = GLOBAL_API_MAX_REQUESTS
                window = GLOBAL_API_WINDOW_SECONDS
                redis_key = f"vaultic:rate_limit:global:ip:{client_ip}"

            result = await check_sliding_window_rate_limit(redis, redis_key, max_requests, window)
            rl_headers = build_rate_limit_headers(result)

            if not result.allowed:
                response = JSONResponse(
                    status_code=429,
                    content={
                        "error": "rate_limit_exceeded",
                        "error_description": (
                            f"Rate limit exceeded. Max {max_requests} requests per {window} seconds."
                        ),
                    },
                    headers=rl_headers,
                )
                await response(scope, receive, send)
                return

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                mutable = MutableHeaders(scope=message)
                state = scope.get("state") or {}
                dep_headers = state.get("rate_limit_headers") if isinstance(state, dict) else None
                effective_headers = dep_headers or rl_headers
                for k, v in effective_headers.items():
                    if k not in mutable:
                        mutable[k] = v
            await send(message)

        await self.app(scope, receive, send_wrapper)
