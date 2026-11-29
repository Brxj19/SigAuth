"""Browser SSO session helpers for Vaultic authorize & admin console flows (SEC-05).

Security invariants:
- Cookie uses `__Host-vaultic_sso` over HTTPS (enforcing Secure, Path=/, no Domain)
  and falls back to `vaultic_sso` over HTTP in local development.
- Sessions store `created_at_ts` and `max_lifetime_seconds`; absolute expiry is
  strictly enforced on every read and touch (activity never extends past absolute TTL).
- User-Agent binding stores a SHA-256 digest of the User-Agent; mismatches revoke
  and reject the session.
- Per-user concurrent browser sessions are tracked in a Redis ZSET scored by creation
  timestamp and atomically capped at `MAX_CONCURRENT_BROWSER_SESSIONS` (default 5),
  evicting the oldest sessions first.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings

HTTPS_SESSION_COOKIE_NAME = "__Host-vaultic_sso"
HTTP_SESSION_COOKIE_NAME = "vaultic_sso"
LEGACY_SESSION_COOKIE_NAME = "sigauth_sso"

BROWSER_SESSION_KEY_PREFIX = "vaultic:browser_session"
BROWSER_SESSION_USER_ZSET_PREFIX = "vaultic:browser_sessions"

# Atomic concurrent-session registration & oldest-session eviction Lua script:
# - Deletes underlying session keys for pruned stale entries (prevents orphaned live sessions)
# - Enforces max_sessions cap by evicting oldest sessions first
# - Only extends ZSET TTL (never shrinks tracking window for longer-lived sessions)
_REGISTER_SESSION_LUA = """
local zkey = KEYS[1]
local session_id = ARGV[1]
local created_ts = tonumber(ARGV[2])
local max_lifetime = tonumber(ARGV[3])
local max_sessions = tonumber(ARGV[4])
local key_prefix = ARGV[5]

local stale = redis.call('ZRANGEBYSCORE', zkey, '-inf', created_ts - max_lifetime)
if #stale > 0 then
    redis.call('ZREMRANGEBYSCORE', zkey, '-inf', created_ts - max_lifetime)
    for _, sid in ipairs(stale) do
        redis.call('DEL', key_prefix .. ':' .. sid)
    end
end

redis.call('ZADD', zkey, created_ts, session_id)

local count = redis.call('ZCARD', zkey)
local evicted = {}
if count > max_sessions then
    local excess = count - max_sessions
    evicted = redis.call('ZRANGE', zkey, 0, excess - 1)
    if #evicted > 0 then
        redis.call('ZREMRANGEBYRANK', zkey, 0, excess - 1)
        for _, sid in ipairs(evicted) do
            redis.call('DEL', key_prefix .. ':' .. sid)
        end
    end
end

local cur_ttl = redis.call('TTL', zkey)
local target_ttl = math.ceil(max_lifetime)
if cur_ttl < target_ttl then
    redis.call('EXPIRE', zkey, target_ttl)
end
return evicted
"""


def session_fingerprint(session_id: Optional[str]) -> str:
    """Return a non-reversible truncated SHA-256 fingerprint safe for audit logs (never raw cookie)."""
    if not session_id:
        return "unknown"
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:16]


def _cookie_secure() -> bool:
    return settings.ISSUER_URL.strip().lower().startswith("https://")


def get_browser_session_cookie_name() -> str:
    return HTTPS_SESSION_COOKIE_NAME if _cookie_secure() else HTTP_SESSION_COOKIE_NAME


def _browser_session_key(session_id: str) -> str:
    return f"{BROWSER_SESSION_KEY_PREFIX}:{session_id}"


def _browser_session_user_key(user_id: str) -> str:
    return f"{BROWSER_SESSION_USER_ZSET_PREFIX}:{user_id}"


def hash_user_agent(user_agent: str) -> str:
    return hashlib.sha256((user_agent or "").strip().encode("utf-8")).hexdigest()


def read_browser_session_id(request: Request) -> Optional[str]:
    return request.cookies.get(get_browser_session_cookie_name())


def attach_browser_session_cookie(
    response: Response,
    session_id: str,
    *,
    max_age: Optional[int] = None,
) -> None:
    ttl = int(max_age) if max_age is not None else settings.BROWSER_SSO_TTL_SECONDS
    response.set_cookie(
        key=get_browser_session_cookie_name(),
        value=session_id,
        max_age=max(ttl, 1),
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


def clear_browser_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=get_browser_session_cookie_name(),
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )
    # Also clean up legacy cookie name if a browser still carries it
    response.delete_cookie(
        key=LEGACY_SESSION_COOKIE_NAME,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


async def resolve_org_session_lifetime(
    db: Optional[AsyncSession],
    org_id: Optional[UUID],
) -> int:
    """Resolve absolute browser session lifetime from org_security_policies or default."""
    if db is not None and org_id is not None:
        from app.models.org_security_policy import OrgSecurityPolicy

        result = await db.execute(
            select(OrgSecurityPolicy.session_lifetime_seconds).where(
                OrgSecurityPolicy.org_id == org_id
            )
        )
        configured = result.scalar_one_or_none()
        if configured is not None and int(configured) >= 300:
            return int(configured)
    return int(settings.BROWSER_SSO_TTL_SECONDS)


async def create_browser_session(
    redis: aioredis.Redis,
    *,
    user_id: str,
    org_id: str,
    email: str,
    client_id: str = "admin-console",
    token_jti: str = "",
    user_agent: str = "",
    ip_address: str = "",
    max_lifetime_seconds: Optional[int] = None,
    max_concurrent_sessions: Optional[int] = None,
    now_ts: Optional[float] = None,
) -> str:
    session_id = secrets.token_urlsafe(32)
    created_ts = time.time() if now_ts is None else float(now_ts)
    now_iso = datetime.fromtimestamp(created_ts, tz=timezone.utc).isoformat()
    max_lifetime = max(
        60, int(max_lifetime_seconds or settings.BROWSER_SSO_TTL_SECONDS)
    )
    max_sessions = max(
        1, int(max_concurrent_sessions or settings.MAX_CONCURRENT_BROWSER_SESSIONS)
    )

    payload = {
        "session_id": session_id,
        "user_id": user_id,
        "org_id": org_id,
        "email": email,
        "client_id": client_id,
        "jti": token_jti,
        "user_agent": user_agent,
        "ua_hash": hash_user_agent(user_agent),
        "ip_address": ip_address,
        "created_at": now_iso,
        "created_at_ts": created_ts,
        "max_lifetime_seconds": max_lifetime,
        "last_seen_at": now_iso,
    }

    await redis.set(
        _browser_session_key(session_id),
        json.dumps(payload),
        ex=max_lifetime,
    )

    user_zkey = _browser_session_user_key(user_id)
    if hasattr(redis, "eval"):
        await redis.eval(
            _REGISTER_SESSION_LUA,
            1,
            user_zkey,
            session_id,
            str(created_ts),
            str(max_lifetime),
            str(max_sessions),
            BROWSER_SESSION_KEY_PREFIX,
        )
    else:
        # Fallback for lightweight in-memory test doubles
        stale = await redis.zrange(user_zkey, 0, -1, withscores=True)
        for raw_sid, score in stale or []:
            if float(score) <= created_ts - max_lifetime:
                sid = raw_sid.decode("utf-8") if isinstance(raw_sid, bytes) else str(raw_sid)
                await redis.zrem(user_zkey, sid)
                await redis.delete(_browser_session_key(sid))
        await redis.zadd(user_zkey, {session_id: created_ts})
        count = int(await redis.zcard(user_zkey))
        if count > max_sessions:
            excess = count - max_sessions
            evicted = await redis.zrange(user_zkey, 0, excess - 1)
            if evicted:
                await redis.zremrangebyrank(user_zkey, 0, excess - 1)
                for raw_sid in evicted:
                    sid = raw_sid.decode("utf-8") if isinstance(raw_sid, bytes) else str(raw_sid)
                    await redis.delete(_browser_session_key(sid))
        cur_ttl = int(await redis.ttl(user_zkey) or 0) if hasattr(redis, "ttl") else 0
        if cur_ttl < max_lifetime:
            await redis.expire(user_zkey, max_lifetime)

    return session_id


def _session_remaining_seconds(payload: dict[str, Any], now_ts: float) -> int:
    """Compute remaining seconds until absolute session expiry."""
    max_lifetime = int(payload.get("max_lifetime_seconds") or settings.BROWSER_SSO_TTL_SECONDS)
    created_ts = payload.get("created_at_ts")
    if created_ts is None:
        created_iso = payload.get("created_at")
        if not created_iso:
            return 0
        try:
            created_ts = datetime.fromisoformat(str(created_iso)).timestamp()
        except ValueError:
            return 0
    elapsed = now_ts - float(created_ts)
    return int(max_lifetime - elapsed)


async def get_browser_session_with_meta(
    redis: aioredis.Redis,
    session_id: str | None,
    *,
    user_agent: Optional[str] = None,
    now_ts: Optional[float] = None,
) -> tuple[Optional[dict[str, Any]], Optional[str], dict[str, Any]]:
    """Load and validate a browser session, also returning safe audit metadata on failure."""
    if not session_id:
        return None, "missing", {}

    raw = await redis.get(_browser_session_key(session_id))
    if not raw:
        return None, "missing", {}

    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("non-dict payload")
    except (json.JSONDecodeError, ValueError):
        await redis.delete(_browser_session_key(session_id))
        return None, "corrupt", {"session_fingerprint": session_fingerprint(session_id)}

    meta = {
        "user_id": payload.get("user_id"),
        "org_id": payload.get("org_id"),
        "session_fingerprint": session_fingerprint(session_id),
    }

    current_ts = time.time() if now_ts is None else float(now_ts)
    if _session_remaining_seconds(payload, current_ts) <= 0:
        await revoke_browser_session(
            redis, session_id, known_user_id=str(payload.get("user_id") or "")
        )
        return None, "expired", meta

    if user_agent is not None and settings.SESSION_BIND_USER_AGENT:
        stored_ua_hash = str(payload.get("ua_hash") or "")
        if not stored_ua_hash and "user_agent" in payload:
            stored_ua_hash = hash_user_agent(str(payload.get("user_agent") or ""))
        current_ua_hash = hash_user_agent(user_agent)
        if stored_ua_hash and not hmac.compare_digest(stored_ua_hash, current_ua_hash):
            await revoke_browser_session(
                redis, session_id, known_user_id=str(payload.get("user_id") or "")
            )
            return None, "ua_mismatch", meta

    return payload, None, meta


async def get_browser_session_checked(
    redis: aioredis.Redis,
    session_id: str | None,
    *,
    user_agent: Optional[str] = None,
    now_ts: Optional[float] = None,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Load and validate a browser session."""
    payload, reason, _ = await get_browser_session_with_meta(
        redis, session_id, user_agent=user_agent, now_ts=now_ts
    )
    return payload, reason


async def get_browser_session(
    redis: aioredis.Redis,
    session_id: str | None,
    *,
    user_agent: Optional[str] = None,
    now_ts: Optional[float] = None,
) -> Optional[dict[str, Any]]:
    payload, _ = await get_browser_session_checked(
        redis, session_id, user_agent=user_agent, now_ts=now_ts
    )
    return payload


async def touch_browser_session(
    redis: aioredis.Redis,
    session_id: str,
    payload: dict[str, Any],
    *,
    now_ts: Optional[float] = None,
) -> bool:
    """Update last_seen_at without extending past absolute lifetime or resurrecting revoked keys."""
    if not session_id or not payload:
        return False

    current_ts = time.time() if now_ts is None else float(now_ts)
    remaining = _session_remaining_seconds(payload, current_ts)
    if remaining <= 0:
        await revoke_browser_session(
            redis, session_id, known_user_id=str(payload.get("user_id") or "")
        )
        return False

    next_payload = dict(payload)
    next_payload["last_seen_at"] = datetime.fromtimestamp(current_ts, tz=timezone.utc).isoformat()
    # xx=True guarantees a concurrently revoked session is NEVER resurrected
    updated = await redis.set(
        _browser_session_key(session_id),
        json.dumps(next_payload),
        ex=remaining,
        xx=True,
    )
    return bool(updated)


async def revoke_browser_session(
    redis: aioredis.Redis,
    session_id: str | None,
    *,
    known_user_id: Optional[str] = None,
) -> int:
    if not session_id:
        return 0

    user_id = known_user_id
    if not user_id:
        raw = await redis.get(_browser_session_key(session_id))
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    user_id = str(parsed.get("user_id") or "")
            except json.JSONDecodeError:
                pass

    deleted = int(await redis.delete(_browser_session_key(session_id)) or 0)
    if user_id:
        await redis.zrem(_browser_session_user_key(user_id), session_id)
    return deleted


async def revoke_all_browser_sessions_for_user(redis: aioredis.Redis, user_id: str) -> int:
    user_zkey = _browser_session_user_key(user_id)
    session_ids = await redis.zrange(user_zkey, 0, -1)
    deleted = 0

    for raw_session_id in session_ids or []:
        session_id = (
            raw_session_id.decode("utf-8")
            if isinstance(raw_session_id, bytes)
            else str(raw_session_id)
        )
        deleted += int(await redis.delete(_browser_session_key(session_id)) or 0)

    await redis.delete(user_zkey)
    return deleted
