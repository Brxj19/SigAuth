"""Role Pydantic schemas (supports allow/deny grants, inheritance, effective preview)."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    # Backward-compatible allow list + explicit allow/deny fields
    permissions: list[str] = Field(default_factory=list)
    allow_permissions: Optional[list[str]] = None
    deny_permissions: list[str] = Field(default_factory=list)
    parent_role_ids: list[UUID] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
    permissions: Optional[list[str]] = None
    allow_permissions: Optional[list[str]] = None
    deny_permissions: Optional[list[str]] = None
    parent_role_ids: Optional[list[UUID]] = None


class RoleResponse(BaseModel):
    id: UUID
    org_id: UUID
    name: str
    description: Optional[str] = None
    permissions: list[str]  # Alias for allow_permissions (backward compat)
    allow_permissions: list[str] = Field(default_factory=list)
    deny_permissions: list[str] = Field(default_factory=list)
    parent_role_ids: list[UUID] = Field(default_factory=list)
    effective_permissions: list[str] = Field(default_factory=list)
    is_system: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RoleListResponse(BaseModel):
    data: list[RoleResponse]
    pagination: dict[str, Any]
