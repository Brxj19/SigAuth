"""Role service: CRUD, allow/deny permission grants, and cycle/depth-safe inheritance."""

from collections import defaultdict, deque
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.permission import Permission
from app.models.role import Role
from app.models.role_inheritance import RoleInheritance
from app.models.role_permission import RolePermission
from app.services.permission_service import MAX_INHERITANCE_DEPTH
from app.utils.pagination import (
    build_pagination_response,
    decode_cursor,
    encode_cursor,
)


class RoleNotFoundError(LookupError):
    """Raised when a role does not exist in the specified organization."""


class SystemRoleImmutableError(PermissionError):
    """Raised when attempting to modify or delete a system role."""


class RoleValidationError(ValueError):
    """Raised on unknown permission keys, conflicting grants, cycles, or depth overflow."""


async def _load_permissions_for_org(
    db: AsyncSession,
    org_id: UUID,
    keys: set[str],
) -> dict[str, Permission]:
    """Fetch permissions matching `keys` that belong to system or `org_id`."""
    if not keys:
        return {}
    result = await db.execute(
        select(Permission).where(
            Permission.key.in_(keys),
            or_(Permission.org_id.is_(None), Permission.org_id == org_id),
        )
    )
    by_key: dict[str, Permission] = {}
    for perm in result.scalars().all():
        # Prefer org-scoped if somehow shadowed; partial unique indexes prevent collisions.
        by_key[perm.key] = perm
    return by_key


async def _sync_role_permissions(
    db: AsyncSession,
    role: Role,
    allow_keys: list[str],
    deny_keys: list[str],
) -> None:
    """Validate and replace a role's allow & deny permission grants."""
    allow_set = {k.strip() for k in allow_keys if k and k.strip()}
    deny_set = {k.strip() for k in deny_keys if k and k.strip()}

    overlap = allow_set & deny_set
    if overlap:
        raise RoleValidationError(
            f"Permissions cannot be both allowed and denied on the same role: {sorted(overlap)}"
        )

    all_keys = allow_set | deny_set
    perm_map = await _load_permissions_for_org(db, role.org_id, all_keys)
    unknown = sorted(all_keys - set(perm_map.keys()))
    if unknown:
        raise RoleValidationError(f"Unknown permission key(s): {', '.join(unknown)}")

    existing = await db.execute(select(RolePermission).where(RolePermission.role_id == role.id))
    for rp in existing.scalars().all():
        await db.delete(rp)
    await db.flush()

    for key in sorted(allow_set):
        db.add(
            RolePermission(
                role_id=role.id,
                permission_id=perm_map[key].id,
                effect="allow",
            )
        )
    for key in sorted(deny_set):
        db.add(
            RolePermission(
                role_id=role.id,
                permission_id=perm_map[key].id,
                effect="deny",
            )
        )
    await db.flush()


async def _sync_role_inheritance(
    db: AsyncSession,
    role: Role,
    parent_role_ids: list[UUID],
) -> None:
    """Validate and replace a role's parent inheritance edges (same-org, acyclic, depth <= 3)."""
    deduped_parents = list(dict.fromkeys(parent_role_ids))

    if role.id in deduped_parents:
        raise RoleValidationError("A role cannot inherit from itself")

    # Lock all roles in this org in deterministic ID order to serialize DAG edits (prevents TOCTOU)
    org_roles_res = await db.execute(
        select(Role.id, Role.name)
        .where(Role.org_id == role.org_id)
        .order_by(Role.id.asc())
        .with_for_update()
    )
    org_roles = {row[0]: row[1] for row in org_roles_res.fetchall()}

    for pid in deduped_parents:
        if pid not in org_roles:
            raise RoleNotFoundError(f"Parent role {pid} not found in organization")

    # Load full org inheritance graph and simulate the proposed edge set for `role.id`
    edges_res = await db.execute(
        select(RoleInheritance.role_id, RoleInheritance.parent_role_id).where(
            RoleInheritance.role_id.in_(org_roles.keys())
        )
    )
    parents_of: dict[UUID, set[UUID]] = defaultdict(set)
    children_of: dict[UUID, set[UUID]] = defaultdict(set)
    for child_id, parent_id in edges_res.fetchall():
        if child_id == role.id:
            continue  # Replaced by deduped_parents
        parents_of[child_id].add(parent_id)
        children_of[parent_id].add(child_id)

    for pid in deduped_parents:
        parents_of[role.id].add(pid)
        children_of[pid].add(role.id)

    # 1. Cycle check: verify `role.id` is not reachable walking ancestors from its new parents
    visited: set[UUID] = set()
    queue = deque(deduped_parents)
    while queue:
        curr = queue.popleft()
        if curr == role.id:
            raise RoleValidationError("Circular role inheritance is not permitted")
        if curr in visited:
            continue
        visited.add(curr)
        queue.extend(parents_of.get(curr, ()))

    # 2. Max depth check across the affected sub-DAG: max_descendant_depth + max_ancestor_depth <= MAX_INHERITANCE_DEPTH
    def _max_depth(start: UUID, adjacency: dict[UUID, set[UUID]]) -> int:
        best = 0
        q: deque[tuple[UUID, int]] = deque([(start, 0)])
        seen_depth: dict[UUID, int] = {start: 0}
        while q:
            node, depth = q.popleft()
            if depth > best:
                best = depth
            if depth > MAX_INHERITANCE_DEPTH + 1:
                return depth
            for nxt in adjacency.get(node, ()):
                nxt_depth = depth + 1
                if nxt_depth > seen_depth.get(nxt, -1):
                    seen_depth[nxt] = nxt_depth
                    q.append((nxt, nxt_depth))
        return best

    ancestor_depth = _max_depth(role.id, parents_of)
    descendant_depth = _max_depth(role.id, children_of)
    if ancestor_depth + descendant_depth > MAX_INHERITANCE_DEPTH:
        raise RoleValidationError(
            f"Role inheritance depth exceeds maximum of {MAX_INHERITANCE_DEPTH} levels"
        )

    # Commit updated edges in session
    existing_edges = await db.execute(
        select(RoleInheritance).where(RoleInheritance.role_id == role.id)
    )
    for edge in existing_edges.scalars().all():
        await db.delete(edge)
    await db.flush()

    for pid in deduped_parents:
        db.add(RoleInheritance(role_id=role.id, parent_role_id=pid))
    await db.flush()


async def get_role_grants(db: AsyncSession, role_id: UUID) -> tuple[list[str], list[str]]:
    """Return `(allow_keys, deny_keys)` sorted lists for a role."""
    result = await db.execute(
        select(Permission.key, RolePermission.effect)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
        .order_by(Permission.key.asc())
    )
    allow_keys: list[str] = []
    deny_keys: list[str] = []
    for key, effect in result.fetchall():
        if effect == "deny":
            deny_keys.append(key)
        else:
            allow_keys.append(key)
    return allow_keys, deny_keys


async def get_role_permission_keys(db: AsyncSession, role_id: UUID) -> list[str]:
    """Return allowed permission keys for a role (backward-compatible helper)."""
    allow_keys, _ = await get_role_grants(db, role_id)
    return allow_keys


async def get_role_parent_ids(db: AsyncSession, role_id: UUID) -> list[UUID]:
    """Return direct parent role UUIDs inherited by `role_id`."""
    result = await db.execute(
        select(RoleInheritance.parent_role_id).where(RoleInheritance.role_id == role_id)
    )
    return [row[0] for row in result.fetchall()]


async def create_role(
    db: AsyncSession,
    org_id: UUID,
    name: str,
    description: Optional[str] = None,
    allow_permissions: Optional[list[str]] = None,
    deny_permissions: Optional[list[str]] = None,
    parent_role_ids: Optional[list[UUID]] = None,
) -> Role:
    """Create a custom role (is_system=False) with allow/deny grants and optional inheritance."""
    role = Role(
        org_id=org_id,
        name=name,
        description=description,
        is_system=False,
    )
    db.add(role)
    await db.flush()

    await _sync_role_permissions(db, role, allow_permissions or [], deny_permissions or [])
    if parent_role_ids:
        await _sync_role_inheritance(db, role, parent_role_ids)

    return role


async def get_role(
    db: AsyncSession,
    role_id: UUID,
    org_id: Optional[UUID] = None,
) -> Optional[Role]:
    """Get role by ID (optionally enforcing `org_id` tenant boundary)."""
    query = select(Role).where(Role.id == role_id)
    if org_id is not None:
        query = query.where(Role.org_id == org_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def list_roles(
    db: AsyncSession,
    org_id: UUID,
    limit: int = 50,
    cursor: Optional[str] = None,
) -> dict[str, Any]:
    """List all roles (system + custom) for an org."""
    query = select(Role).where(Role.org_id == org_id)

    if cursor:
        cursor_data = decode_cursor(cursor)
        if cursor_data:
            from datetime import datetime as dt

            cursor_created = dt.fromisoformat(cursor_data["created_at"])
            query = query.where(Role.created_at < cursor_created)

    count_query = select(func.count()).select_from(Role).where(Role.org_id == org_id)
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.order_by(Role.is_system.desc(), Role.created_at.desc()).limit(limit + 1)
    result = await db.execute(query)
    records = list(result.scalars().all())

    has_more = len(records) > limit
    if has_more:
        records = records[:limit]

    next_cursor = None
    if has_more and records:
        last = records[-1]
        next_cursor = encode_cursor(str(last.id), last.created_at)

    return {
        "data": records,
        "pagination": build_pagination_response(records, total, limit, has_more, next_cursor),
    }


async def update_role(
    db: AsyncSession,
    org_id: UUID,
    role_id: UUID,
    name: Optional[str] = None,
    description: Optional[str] = None,
    allow_permissions: Optional[list[str]] = None,
    deny_permissions: Optional[list[str]] = None,
    parent_role_ids: Optional[list[UUID]] = None,
) -> Role:
    """Update a custom role within `org_id`. Checks org ownership BEFORE `is_system`."""
    role = await get_role(db, role_id, org_id=org_id)
    if not role:
        raise RoleNotFoundError("Role not found")

    if role.is_system:
        raise SystemRoleImmutableError("Cannot modify system roles")

    if name is not None:
        role.name = name
    if description is not None:
        role.description = description

    if allow_permissions is not None or deny_permissions is not None:
        cur_allow, cur_deny = await get_role_grants(db, role.id)
        next_allow = allow_permissions if allow_permissions is not None else cur_allow
        next_deny = deny_permissions if deny_permissions is not None else cur_deny
        await _sync_role_permissions(db, role, next_allow, next_deny)

    if parent_role_ids is not None:
        await _sync_role_inheritance(db, role, parent_role_ids)

    await db.flush()
    return role


async def delete_role(db: AsyncSession, org_id: UUID, role_id: UUID) -> Role:
    """Delete a custom role within `org_id`. Rejects system roles."""
    role = await get_role(db, role_id, org_id=org_id)
    if not role:
        raise RoleNotFoundError("Role not found")

    if role.is_system:
        raise SystemRoleImmutableError("Cannot delete system roles")

    await db.delete(role)
    await db.flush()
    return role
