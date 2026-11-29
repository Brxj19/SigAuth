"""Permissions registry router: list system + org-custom permissions, CRUD custom org permissions."""

from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_redis, require_any_permission, require_permission
from app.models.permission import Permission
from app.schemas.permission import (
    PermissionCreate,
    PermissionListResponse,
    PermissionResponse,
)
from app.services.audit_service import write_audit_event
from app.services.permission_service import (
    CUSTOM_PERMISSION_KEY_RE,
    invalidate_org_permissions,
    is_platform_reserved_key,
    is_wildcard_key,
)

router = APIRouter(
    prefix="/api/v1/organizations/{org_id}/permissions", tags=["permissions"]
)


def _to_response(perm: Permission) -> PermissionResponse:
    return PermissionResponse(
        id=perm.id,
        key=perm.key,
        display_name=perm.display_name,
        description=perm.description,
        category=perm.category,
        org_id=perm.org_id,
        is_system=perm.is_system,
        is_wildcard=is_wildcard_key(perm.key),
        created_at=perm.created_at,
    )


@router.get("", response_model=PermissionListResponse)
async def list_permissions_endpoint(
    org_id: UUID,
    include_wildcards: bool = Query(True),
    current_user: dict = Depends(require_any_permission("org.roles.read", "org.apps.read")),
    db: AsyncSession = Depends(get_db),
):
    """List all system permissions and org-custom permissions available to this organization."""
    result = await db.execute(
        select(Permission)
        .where(or_(Permission.org_id.is_(None), Permission.org_id == org_id))
        .order_by(Permission.category.asc(), Permission.key.asc())
    )
    rows = list(result.scalars().all())

    items: list[PermissionResponse] = []
    by_category: dict[str, list[PermissionResponse]] = {}
    for perm in rows:
        if not current_user["is_super_admin"] and is_platform_reserved_key(perm.key):
            continue
        if not include_wildcards and is_wildcard_key(perm.key):
            continue
        resp = _to_response(perm)
        items.append(resp)
        by_category.setdefault(resp.category, []).append(resp)

    return PermissionListResponse(data=items, by_category=by_category)


@router.post("", response_model=PermissionResponse, status_code=201)
async def create_custom_permission_endpoint(
    org_id: UUID,
    body: PermissionCreate,
    current_user: dict = Depends(require_permission("org.roles.create")),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Create a custom org-scoped permission under the `custom.<key>` namespace."""
    key = body.key.strip().lower()
    if not CUSTOM_PERMISSION_KEY_RE.match(key):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_permission_key",
                "error_description": (
                    "Custom permission keys must match 'custom.<resource>.<action>' "
                    "(lowercase letters, digits, underscores, dots; no wildcards)."
                ),
            },
        )

    perm = Permission(
        key=key,
        display_name=body.display_name or key,
        description=body.description,
        category=(body.category or "custom").strip().lower(),
        org_id=org_id,
        is_system=False,
    )
    db.add(perm)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "error": "permission_exists",
                "error_description": f"Permission '{key}' already exists in this organization",
            },
        )

    await write_audit_event(
        db,
        event_type="permission.created",
        resource_type="permission",
        resource_id=str(perm.id),
        org_id=org_id,
        actor_id=current_user["user_id"],
        metadata={"key": perm.key, "category": perm.category},
    )
    await db.commit()
    await invalidate_org_permissions(redis, org_id)
    return _to_response(perm)


@router.delete("/{permission_id}", status_code=204)
async def delete_custom_permission_endpoint(
    org_id: UUID,
    permission_id: UUID,
    current_user: dict = Depends(require_permission("org.roles.delete")),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Delete an org-custom permission. Rejects system permissions."""
    result = await db.execute(select(Permission).where(Permission.id == permission_id))
    perm = result.scalar_one_or_none()
    if not perm or (perm.org_id is not None and perm.org_id != org_id):
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "error_description": "Permission not found"},
        )
    if perm.is_system or perm.org_id is None:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "forbidden",
                "error_description": "Cannot delete system permissions",
            },
        )

    perm_key = perm.key
    await db.delete(perm)
    await db.flush()
    await write_audit_event(
        db,
        event_type="permission.deleted",
        resource_type="permission",
        resource_id=str(permission_id),
        org_id=org_id,
        actor_id=current_user["user_id"],
        metadata={"key": perm_key},
    )
    await db.commit()
    await invalidate_org_permissions(redis, org_id)
