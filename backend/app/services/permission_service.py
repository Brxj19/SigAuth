"""Permission resolution service — recursive CTE, deny-wins wildcards, atomic Redis cache.

Implements specs/architecture/data-model.md §8 and specs/DECISIONS.md §2.
"""

from __future__ import annotations

import json
import logging
import re
from uuid import UUID

import redis.asyncio as aioredis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

CACHE_KEY_PREFIX = "vaultic:perms"
CACHE_VERSION_PREFIX = "vaultic:perms:ver"
CACHE_TTL_SECONDS = 300

# Resolved decision (specs/DECISIONS.md §2.6): cap role inheritance depth at 3 levels.
MAX_INHERITANCE_DEPTH = 3

# Standard OIDC scopes govern identity/session claims rather than RBAC permission narrowing.
STANDARD_OIDC_SCOPES = frozenset({"openid", "profile", "email", "offline_access", "address", "phone"})

PERMISSION_KEY_RE = re.compile(
    r"^(?:\*|[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+|[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*\.\*)$"
)
CUSTOM_PERMISSION_KEY_RE = re.compile(r"^custom\.[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")


def is_wildcard_key(key: str) -> bool:
    """Return True if a permission key is a wildcard pattern (`*` or `foo.*`)."""
    cleaned = (key or "").strip()
    return cleaned == "*" or cleaned.endswith(".*")


def is_platform_reserved_key(key: str) -> bool:
    """Return True if a permission key is reserved for platform_admin only."""
    cleaned = (key or "").strip()
    return cleaned == "*" or cleaned.startswith("platform.")


def matches_pattern(pattern: str, target: str) -> bool:
    """Return True if permission pattern matches a concrete target key."""
    if not pattern or not target:
        return False
    if pattern == "*" or pattern == target:
        return True
    if pattern.endswith(".*"):
        prefix = pattern[:-1]  # e.g. "org.users."
        return target.startswith(prefix)
    return False


def matches_any(patterns: set[str] | frozenset[str], target: str) -> bool:
    """Return True if any pattern in `patterns` matches `target`."""
    if not target or not patterns:
        return False
    if target in patterns or "*" in patterns:
        return True
    parts = target.split(".")
    for i in range(len(parts) - 1, 0, -1):
        if ".".join(parts[:i]) + ".*" in patterns:
            return True
    return False


def evaluate_permissions(
    allow_patterns: set[str] | frozenset[str],
    deny_patterns: set[str] | frozenset[str],
    concrete_keys: set[str] | frozenset[str],
) -> set[str]:
    """Expand allow/deny patterns over concrete registry keys with deny-always-wins.

    Guarantees:
    - Exact deny (`org.users.delete`) overrides wildcard allow (`org.*`, `org.users.*`, `*`).
    - Wildcard deny (`org.users.*`, `org.*`, `*`) overrides exact/inherited allow.
    - Returns concrete non-wildcard permission keys only.
    """
    if not allow_patterns or not concrete_keys:
        return set()
    return {
        key
        for key in concrete_keys
        if not is_wildcard_key(key)
        and matches_any(allow_patterns, key)
        and not matches_any(deny_patterns, key)
    }


def has_permission(effective_perms: set[str] | frozenset[str] | list[str], required: str) -> bool:
    """Check if an effective permission set satisfies the required permission.

    Supports exact match and hierarchical wildcards (`*`, `org.*`, `org.users.*`).
    """
    if not required or not effective_perms:
        return False
    perm_set = effective_perms if isinstance(effective_perms, (set, frozenset)) else set(effective_perms)
    return matches_any(perm_set, required)


# Org-isolated, cycle-safe, depth-capped recursive CTE for a user's effective role tree
_USER_GRANTS_SQL = text("""
WITH RECURSIVE user_groups AS (
    SELECT gm.group_id
    FROM group_members gm
    JOIN users u ON u.id = gm.user_id
    JOIN groups g ON g.id = gm.group_id
    WHERE gm.user_id = :user_id
      AND u.org_id = :org_id
      AND u.status = 'active'
      AND u.deleted_at IS NULL
      AND g.org_id = :org_id
),
user_roles AS (
    SELECT gr.role_id
    FROM group_roles gr
    JOIN roles r ON r.id = gr.role_id
    WHERE gr.group_id IN (SELECT group_id FROM user_groups)
      AND r.org_id = :org_id
),
role_tree AS (
    SELECT role_id, 0 AS depth, ARRAY[role_id] AS path
    FROM user_roles
    UNION ALL
    SELECT ri.parent_role_id, rt.depth + 1, rt.path || ri.parent_role_id
    FROM role_inheritance ri
    JOIN role_tree rt ON ri.role_id = rt.role_id
    JOIN roles pr ON pr.id = ri.parent_role_id
    WHERE rt.depth < :max_depth
      AND pr.org_id = :org_id
      AND NOT (ri.parent_role_id = ANY(rt.path))
),
all_roles AS (
    SELECT DISTINCT role_id FROM role_tree
)
SELECT p.key, rp.effect
FROM role_permissions rp
JOIN permissions p ON p.id = rp.permission_id
WHERE rp.role_id IN (SELECT role_id FROM all_roles)
  AND (p.org_id IS NULL OR p.org_id = :org_id)
""")

_USER_EFFECTIVE_ROLES_SQL = text("""
WITH RECURSIVE user_groups AS (
    SELECT gm.group_id
    FROM group_members gm
    JOIN users u ON u.id = gm.user_id
    JOIN groups g ON g.id = gm.group_id
    WHERE gm.user_id = :user_id
      AND u.org_id = :org_id
      AND u.status = 'active'
      AND u.deleted_at IS NULL
      AND g.org_id = :org_id
),
user_roles AS (
    SELECT gr.role_id
    FROM group_roles gr
    JOIN roles r ON r.id = gr.role_id
    WHERE gr.group_id IN (SELECT group_id FROM user_groups)
      AND r.org_id = :org_id
),
role_tree AS (
    SELECT role_id, 0 AS depth, ARRAY[role_id] AS path
    FROM user_roles
    UNION ALL
    SELECT ri.parent_role_id, rt.depth + 1, rt.path || ri.parent_role_id
    FROM role_inheritance ri
    JOIN role_tree rt ON ri.role_id = rt.role_id
    JOIN roles pr ON pr.id = ri.parent_role_id
    WHERE rt.depth < :max_depth
      AND pr.org_id = :org_id
      AND NOT (ri.parent_role_id = ANY(rt.path))
)
SELECT DISTINCT r.id, r.name
FROM roles r
JOIN role_tree rt ON rt.role_id = r.id
WHERE r.org_id = :org_id
ORDER BY r.name ASC
""")

_SINGLE_ROLE_GRANTS_SQL = text("""
WITH RECURSIVE role_tree AS (
    SELECT r.id AS role_id, 0 AS depth, ARRAY[r.id] AS path
    FROM roles r
    WHERE r.id = :role_id AND r.org_id = :org_id
    UNION ALL
    SELECT ri.parent_role_id, rt.depth + 1, rt.path || ri.parent_role_id
    FROM role_inheritance ri
    JOIN role_tree rt ON ri.role_id = rt.role_id
    JOIN roles pr ON pr.id = ri.parent_role_id
    WHERE rt.depth < :max_depth
      AND pr.org_id = :org_id
      AND NOT (ri.parent_role_id = ANY(rt.path))
)
SELECT p.key, rp.effect
FROM role_permissions rp
JOIN permissions p ON p.id = rp.permission_id
WHERE rp.role_id IN (SELECT DISTINCT role_id FROM role_tree)
  AND (p.org_id IS NULL OR p.org_id = :org_id)
""")

_CONCRETE_KEYS_SQL = text("""
SELECT key
FROM permissions
WHERE (org_id IS NULL OR org_id = :org_id)
  AND key <> '*'
  AND key NOT LIKE '%.*'
""")

_DESCENDANT_ROLES_SQL = text("""
WITH RECURSIVE child_tree AS (
    SELECT ri.role_id, 1 AS depth, ARRAY[ri.parent_role_id, ri.role_id] AS path
    FROM role_inheritance ri
    JOIN roles r ON r.id = ri.role_id
    WHERE ri.parent_role_id = :role_id
      AND r.org_id = :org_id
    UNION ALL
    SELECT ri.role_id, ct.depth + 1, ct.path || ri.role_id
    FROM role_inheritance ri
    JOIN child_tree ct ON ri.parent_role_id = ct.role_id
    JOIN roles r ON r.id = ri.role_id
    WHERE ct.depth < :max_depth
      AND r.org_id = :org_id
      AND NOT (ri.role_id = ANY(ct.path))
)
SELECT DISTINCT role_id FROM child_tree
""")


async def list_concrete_permission_keys(db: AsyncSession, org_id: UUID) -> set[str]:
    """Return all concrete (non-wildcard) permission keys available in `org_id`."""
    result = await db.execute(_CONCRETE_KEYS_SQL, {"org_id": str(org_id)})
    return {row[0] for row in result.fetchall() if not is_wildcard_key(row[0])}


async def resolve_effective_permissions(
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> set[str]:
    """Resolve a user's concrete effective permissions (org-isolated, depth<=3, deny-wins)."""
    grants_result = await db.execute(
        _USER_GRANTS_SQL,
        {
            "user_id": str(user_id),
            "org_id": str(org_id),
            "max_depth": MAX_INHERITANCE_DEPTH,
        },
    )
    allow_patterns: set[str] = set()
    deny_patterns: set[str] = set()
    for key, effect in grants_result.fetchall():
        if effect == "deny":
            deny_patterns.add(key)
        elif effect == "allow":
            allow_patterns.add(key)

    if not allow_patterns:
        return set()

    concrete_keys = await list_concrete_permission_keys(db, org_id)
    return evaluate_permissions(allow_patterns, deny_patterns, concrete_keys)


async def resolve_role_effective_permissions(
    db: AsyncSession,
    role_id: UUID,
    org_id: UUID,
) -> set[str]:
    """Resolve concrete effective permissions for a single role including inherited parents."""
    grants_result = await db.execute(
        _SINGLE_ROLE_GRANTS_SQL,
        {
            "role_id": str(role_id),
            "org_id": str(org_id),
            "max_depth": MAX_INHERITANCE_DEPTH,
        },
    )
    allow_patterns: set[str] = set()
    deny_patterns: set[str] = set()
    for key, effect in grants_result.fetchall():
        if effect == "deny":
            deny_patterns.add(key)
        elif effect == "allow":
            allow_patterns.add(key)

    if not allow_patterns:
        return set()

    concrete_keys = await list_concrete_permission_keys(db, org_id)
    return evaluate_permissions(allow_patterns, deny_patterns, concrete_keys)


async def expand_permission_patterns(
    db: AsyncSession,
    org_id: UUID,
    patterns: set[str] | list[str],
) -> set[str]:
    """Expand wildcard/exact patterns to concrete permission keys in `org_id`."""
    pattern_set = {p.strip() for p in patterns if p and p.strip()}
    if not pattern_set:
        return set()
    concrete_keys = await list_concrete_permission_keys(db, org_id)
    return {k for k in concrete_keys if matches_any(pattern_set, k)}


async def resolve_role_denied_concrete_permissions(
    db: AsyncSession,
    role_id: UUID,
    org_id: UUID,
) -> set[str]:
    """Return all concrete permission keys denied by `role_id` (including inherited parents)."""
    grants_result = await db.execute(
        _SINGLE_ROLE_GRANTS_SQL,
        {
            "role_id": str(role_id),
            "org_id": str(org_id),
            "max_depth": MAX_INHERITANCE_DEPTH,
        },
    )
    deny_patterns = {key for key, effect in grants_result.fetchall() if effect == "deny"}
    if not deny_patterns:
        return set()
    return await expand_permission_patterns(db, org_id, deny_patterns)


async def resolve_descendant_role_ids(
    db: AsyncSession,
    role_id: UUID,
    org_id: UUID,
) -> list[UUID]:
    """Return all descendant role UUIDs in `org_id` that inherit from `role_id`."""
    result = await db.execute(
        _DESCENDANT_ROLES_SQL,
        {
            "role_id": str(role_id),
            "org_id": str(org_id),
            "max_depth": MAX_INHERITANCE_DEPTH,
        },
    )
    return [row[0] for row in result.fetchall()]


async def resolve_effective_roles(
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> list[tuple[UUID, str]]:
    """Return distinct (role_id, role_name) pairs for a user including inherited parent roles."""
    result = await db.execute(
        _USER_EFFECTIVE_ROLES_SQL,
        {
            "user_id": str(user_id),
            "org_id": str(org_id),
            "max_depth": MAX_INHERITANCE_DEPTH,
        },
    )
    return [(row[0], row[1]) for row in result.fetchall()]


async def resolve_role_names(
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> list[str]:
    """Get distinct effective role names for a user in an org (including inherited roles)."""
    roles = await resolve_effective_roles(db, user_id, org_id)
    return [name for _, name in roles]


async def resolve_role_ids(
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> set[UUID]:
    """Get distinct effective role UUIDs for a user in an org (including inherited roles)."""
    roles = await resolve_effective_roles(db, user_id, org_id)
    return {role_id for role_id, _ in roles}


# ---------------------------------------------------------------------------
# Atomic org-versioned Redis caching
# ---------------------------------------------------------------------------

def _org_version_key(org_id: UUID) -> str:
    return f"{CACHE_VERSION_PREFIX}:{org_id}"


def _user_cache_key(org_id: UUID, version: str, user_id: UUID) -> str:
    return f"{CACHE_KEY_PREFIX}:{org_id}:v{version}:{user_id}"


async def _get_org_version(redis: aioredis.Redis, org_id: UUID) -> str:
    ver = await redis.get(_org_version_key(org_id))
    if ver is None:
        return "0"
    if isinstance(ver, bytes):
        return ver.decode("utf-8", errors="ignore") or "0"
    return str(ver)


async def get_cached_permissions(
    redis: aioredis.Redis | None,
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> set[str]:
    """Return effective permissions from Redis cache, failing closed to Postgres on errors."""
    cache_key: str | None = None
    if redis is not None:
        try:
            ver = await _get_org_version(redis, org_id)
            cache_key = _user_cache_key(org_id, ver, user_id)
            cached = await redis.get(cache_key)
            if cached is not None:
                parsed = json.loads(cached)
                if isinstance(parsed, list) and all(isinstance(p, str) for p in parsed):
                    return set(parsed)
                logger.warning("Corrupted permission cache payload for key=%s; recomputing", cache_key)
                await redis.delete(cache_key)
        except (RedisError, json.JSONDecodeError, TypeError) as exc:
            logger.warning("Permission cache read failed (falling back to DB): %s", exc)
            cache_key = None

    perms = await resolve_effective_permissions(db, user_id, org_id)

    if redis is not None and cache_key is not None:
        try:
            await redis.set(cache_key, json.dumps(sorted(perms)), ex=CACHE_TTL_SECONDS)
        except RedisError as exc:
            logger.warning("Permission cache write failed: %s", exc)

    return perms


async def invalidate_org_permissions(
    redis: aioredis.Redis | None,
    org_id: UUID,
) -> int:
    """Atomically invalidate all cached permissions for an org via O(1) version bump.

    Must be called strictly AFTER `await db.commit()`.
    """
    if redis is None:
        return 0
    try:
        new_ver = await redis.incr(_org_version_key(org_id))
        return int(new_ver)
    except RedisError as exc:
        logger.warning("Failed to invalidate org permission cache for org=%s: %s", org_id, exc)
        return 0


async def invalidate_user_permissions(
    redis: aioredis.Redis | None,
    org_id: UUID,
    user_id: UUID,
) -> None:
    """Invalidate cached permissions safely via atomic org version bump (eliminates DEL/SET race)."""
    _ = user_id
    await invalidate_org_permissions(redis, org_id)


# ---------------------------------------------------------------------------
# App-scoped token permission narrowing
# ---------------------------------------------------------------------------

async def get_app_allowed_permissions(
    db: AsyncSession,
    application_id: UUID,
    org_id: UUID,
) -> set[str]:
    """Return concrete permission keys allowed for `application_id` within `org_id`."""
    result = await db.execute(
        text(
            "SELECT p.key "
            "FROM app_allowed_permissions aap "
            "JOIN applications a ON a.id = aap.application_id "
            "JOIN permissions p ON p.id = aap.permission_id "
            "WHERE aap.application_id = :app_id "
            "  AND a.org_id = :org_id "
            "  AND (p.org_id IS NULL OR p.org_id = :org_id)"
        ),
        {"app_id": str(application_id), "org_id": str(org_id)},
    )
    return {row[0] for row in result.fetchall() if not is_wildcard_key(row[0])}


async def narrow_to_app_scope(
    db: AsyncSession,
    user_permissions: set[str] | list[str],
    application_id: UUID,
    org_id: UUID,
    *,
    is_super_admin: bool = False,
    requested_scopes: set[str] | list[str] | None = None,
) -> set[str]:
    """Narrow permissions to the intersection with app-allowed permissions (and optional permission scopes).

    Secure default per spec §8: if `app_allowed_permissions` is empty, returns `set()`.
    Always emits concrete non-wildcard permission keys (never raw `*`).
    """
    app_perms = await get_app_allowed_permissions(db, application_id, org_id)
    if not app_perms:
        return set()

    if is_super_admin:
        narrowed = set(app_perms)
    else:
        perm_set = user_permissions if isinstance(user_permissions, set) else set(user_permissions)
        narrowed = {key for key in app_perms if has_permission(perm_set, key)}

    # Optional 3rd-layer narrowing: only intersect when non-OIDC permission-shaped scopes are requested.
    if requested_scopes:
        perm_scopes = {
            s
            for s in requested_scopes
            if s and s not in STANDARD_OIDC_SCOPES and PERMISSION_KEY_RE.match(s)
        }
        if perm_scopes:
            narrowed = {key for key in narrowed if matches_any(perm_scopes, key)}

    return narrowed
