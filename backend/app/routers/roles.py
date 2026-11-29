"""Roles router: list, inspect, create, update, delete roles with allow/deny & inheritance."""

from typing import Optional
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_redis, require_permission
from app.schemas.role import RoleCreate, RoleListResponse, RoleResponse, RoleUpdate
from app.services.audit_service import write_audit_event
from app.services.permission_service import (
    expand_permission_patterns,
    has_permission,
    invalidate_org_permissions,
    is_platform_reserved_key,
    resolve_descendant_role_ids,
    resolve_role_effective_permissions,
)
from app.services.role_service import (
    RoleNotFoundError,
    RoleValidationError,
    SystemRoleImmutableError,
    create_role,
    delete_role,
    get_role,
    get_role_grants,
    get_role_parent_ids,
    list_roles,
    update_role,
)

router = APIRouter(
    prefix="/api/v1/organizations/{org_id}/roles", tags=["roles"]
)


async def build_role_response(db: AsyncSession, role) -> RoleResponse:
    allow_keys, deny_keys = await get_role_grants(db, role.id)
    parent_ids = await get_role_parent_ids(db, role.id)
    effective = await resolve_role_effective_permissions(db, role.id, role.org_id)
    return RoleResponse(
        id=role.id,
        org_id=role.org_id,
        name=role.name,
        description=role.description,
        permissions=allow_keys,
        allow_permissions=allow_keys,
        deny_permissions=deny_keys,
        parent_role_ids=parent_ids,
        effective_permissions=sorted(effective),
        is_system=role.is_system,
        created_at=role.created_at,
    )


async def _enforce_delegation_bound(
    db: AsyncSession,
    org_id: UUID,
    role_id: UUID,
    allow_keys: list[str],
    parent_role_ids: list[UUID],
    current_user: dict,
    *,
    removed_deny_patterns: set[str] | None = None,
    check_descendants: bool = False,
) -> None:
    """Prevent privilege escalation: non-super-admins cannot grant or un-deny permissions they lack."""
    if current_user["is_super_admin"]:
        return

    caller_perms = set(current_user.get("permissions") or [])

    for key in allow_keys:
        if is_platform_reserved_key(key):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "privilege_escalation_forbidden",
                    "error_description": (
                        f"Permission '{key.strip()}' is reserved for platform administrators"
                    ),
                },
            )

    # Every inherited parent must itself be dominated by the caller (blocks wrapping org:admin + denies).
    for pid in parent_role_ids:
        parent = await get_role(db, pid, org_id=org_id)
        if parent and parent.name == "super_admin":
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "privilege_escalation_forbidden",
                    "error_description": "Cannot inherit from super_admin role",
                },
            )
        parent_effective = await resolve_role_effective_permissions(db, pid, org_id)
        parent_excess = sorted(p for p in parent_effective if not has_permission(caller_perms, p))
        if parent_excess:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "privilege_escalation_forbidden",
                    "error_description": (
                        "Cannot inherit from a parent role granting permissions you do not hold: "
                        + ", ".join(parent_excess[:5])
                    ),
                },
            )

    # Direct & inherited effective permissions of this role must be dominated by caller
    target_effective = await resolve_role_effective_permissions(db, role_id, org_id)
    unauthorized = sorted(p for p in target_effective if not has_permission(caller_perms, p))
    if unauthorized:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "privilege_escalation_forbidden",
                "error_description": (
                    "Cannot grant permissions you do not hold: "
                    + ", ".join(unauthorized[:5])
                ),
            },
        )

    # Removing/lifting a deny grant requires the caller to hold every concrete permission un-denied.
    if removed_deny_patterns:
        lifted_concrete = await expand_permission_patterns(db, org_id, removed_deny_patterns)
        unauth_lifted = sorted(p for p in lifted_concrete if not has_permission(caller_perms, p))
        if unauth_lifted:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "privilege_escalation_forbidden",
                    "error_description": (
                        "Cannot remove deny rules for permissions you do not hold: "
                        + ", ".join(unauth_lifted[:5])
                    ),
                },
            )

    # When editing a parent role, re-verify all descendant roles remain dominated by caller.
    if check_descendants:
        for desc_id in await resolve_descendant_role_ids(db, role_id, org_id):
            desc_effective = await resolve_role_effective_permissions(db, desc_id, org_id)
            desc_excess = sorted(p for p in desc_effective if not has_permission(caller_perms, p))
            if desc_excess:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "privilege_escalation_forbidden",
                        "error_description": (
                            "Updating this role grants permissions you do not hold to a child role: "
                            + ", ".join(desc_excess[:5])
                        ),
                    },
                )


@router.get("", response_model=RoleListResponse)
async def list_roles_endpoint(
    org_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    cursor: Optional[str] = Query(None),
    current_user: dict = Depends(require_permission("org.roles.read")),
    db: AsyncSession = Depends(get_db),
):
    result = await list_roles(db, org_id, limit, cursor)
    data = [await build_role_response(db, r) for r in result["data"]]
    return RoleListResponse(data=data, pagination=result["pagination"])


@router.get("/{role_id}", response_model=RoleResponse)
async def get_role_endpoint(
    org_id: UUID,
    role_id: UUID,
    current_user: dict = Depends(require_permission("org.roles.read")),
    db: AsyncSession = Depends(get_db),
):
    role = await get_role(db, role_id, org_id=org_id)
    if not role:
        raise HTTPException(
            404,
            detail={"error": "not_found", "error_description": "Role not found"},
        )
    return await build_role_response(db, role)


@router.post("", response_model=RoleResponse, status_code=201)
async def create_role_endpoint(
    org_id: UUID,
    body: RoleCreate,
    current_user: dict = Depends(require_permission("org.roles.create")),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    allow_list = body.allow_permissions if body.allow_permissions is not None else body.permissions
    try:
        role = await create_role(
            db,
            org_id,
            body.name.strip(),
            body.description,
            allow_permissions=allow_list,
            deny_permissions=body.deny_permissions,
            parent_role_ids=body.parent_role_ids,
        )
        cur_allow, cur_deny = await get_role_grants(db, role.id)
        cur_parents = await get_role_parent_ids(db, role.id)
        await _enforce_delegation_bound(
            db, org_id, role.id, cur_allow, cur_parents, current_user
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409,
            detail={
                "error": "role_already_exists",
                "error_description": f"Role '{body.name.strip()}' already exists in this organization",
            },
        )
    except RoleNotFoundError as exc:
        await db.rollback()
        raise HTTPException(404, detail={"error": "not_found", "error_description": str(exc)})
    except RoleValidationError as exc:
        await db.rollback()
        raise HTTPException(400, detail={"error": "invalid_role", "error_description": str(exc)})
    except HTTPException:
        await db.rollback()
        raise

    await write_audit_event(
        db,
        event_type="role.created",
        resource_type="role",
        resource_id=str(role.id),
        org_id=org_id,
        actor_id=current_user["user_id"],
        metadata={
            "name": role.name,
            "allow_permissions": cur_allow,
            "deny_permissions": cur_deny,
            "parent_role_ids": [str(pid) for pid in cur_parents],
        },
    )
    resp = await build_role_response(db, role)
    await db.commit()
    await invalidate_org_permissions(redis, org_id)
    return resp


@router.patch("/{role_id}", response_model=RoleResponse)
async def update_role_endpoint(
    org_id: UUID,
    role_id: UUID,
    body: RoleUpdate,
    current_user: dict = Depends(require_permission("org.roles.update")),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    allow_list = (
        body.allow_permissions
        if body.allow_permissions is not None
        else body.permissions
    )
    existing = await get_role(db, role_id, org_id=org_id)
    if not existing:
        raise HTTPException(
            404, detail={"error": "not_found", "error_description": "Role not found"}
        )
    _, prior_deny = await get_role_grants(db, existing.id)

    try:
        role = await update_role(
            db,
            org_id,
            role_id,
            name=body.name.strip() if body.name is not None else None,
            description=body.description,
            allow_permissions=allow_list,
            deny_permissions=body.deny_permissions,
            parent_role_ids=body.parent_role_ids,
        )
        cur_allow, cur_deny = await get_role_grants(db, role.id)
        cur_parents = await get_role_parent_ids(db, role.id)
        removed_denies = set(prior_deny) - set(cur_deny)
        await _enforce_delegation_bound(
            db,
            org_id,
            role.id,
            cur_allow,
            cur_parents,
            current_user,
            removed_deny_patterns=removed_denies,
            check_descendants=True,
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409,
            detail={
                "error": "role_already_exists",
                "error_description": "A role with that name already exists in this organization",
            },
        )
    except RoleNotFoundError:
        await db.rollback()
        raise HTTPException(
            404, detail={"error": "not_found", "error_description": "Role not found"}
        )
    except SystemRoleImmutableError as exc:
        await db.rollback()
        raise HTTPException(
            403, detail={"error": "forbidden", "error_description": str(exc)}
        )
    except RoleValidationError as exc:
        await db.rollback()
        raise HTTPException(
            400, detail={"error": "invalid_role", "error_description": str(exc)}
        )
    except HTTPException:
        await db.rollback()
        raise

    await write_audit_event(
        db,
        event_type="role.updated",
        resource_type="role",
        resource_id=str(role.id),
        org_id=org_id,
        actor_id=current_user["user_id"],
        metadata={
            "name": role.name,
            "allow_permissions": cur_allow,
            "deny_permissions": cur_deny,
            "parent_role_ids": [str(pid) for pid in cur_parents],
        },
    )
    resp = await build_role_response(db, role)
    await db.commit()
    await invalidate_org_permissions(redis, org_id)
    return resp


@router.delete("/{role_id}", status_code=204)
async def delete_role_endpoint(
    org_id: UUID,
    role_id: UUID,
    current_user: dict = Depends(require_permission("org.roles.delete")),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    try:
        existing = await get_role(db, role_id, org_id=org_id)
        if not existing:
            raise RoleNotFoundError("Role not found")
        if existing.is_system:
            raise SystemRoleImmutableError("Cannot delete system roles")

        prior_allow, prior_deny = await get_role_grants(db, existing.id)
        prior_parents = await get_role_parent_ids(db, existing.id)

        # Prevent deny-removal privilege escalation when deleting a role carrying deny rules
        if prior_deny and not current_user["is_super_admin"]:
            caller_perms = set(current_user.get("permissions") or [])
            lifted = await expand_permission_patterns(db, org_id, set(prior_deny))
            unauth = sorted(p for p in lifted if not has_permission(caller_perms, p))
            if unauth:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "privilege_escalation_forbidden",
                        "error_description": (
                            "Cannot delete a role carrying deny rules for permissions you do not hold"
                        ),
                    },
                )

        deleted = await delete_role(db, org_id, role_id)
    except RoleNotFoundError:
        await db.rollback()
        raise HTTPException(
            404, detail={"error": "not_found", "error_description": "Role not found"}
        )
    except SystemRoleImmutableError as exc:
        await db.rollback()
        raise HTTPException(
            403, detail={"error": "forbidden", "error_description": str(exc)}
        )
    except HTTPException:
        await db.rollback()
        raise

    await write_audit_event(
        db,
        event_type="role.deleted",
        resource_type="role",
        resource_id=str(role_id),
        org_id=org_id,
        actor_id=current_user["user_id"],
        metadata={
            "name": deleted.name,
            "prior_allow_permissions": prior_allow,
            "prior_deny_permissions": prior_deny,
            "prior_parent_role_ids": [str(pid) for pid in prior_parents],
        },
    )
    await db.commit()
    await invalidate_org_permissions(redis, org_id)
