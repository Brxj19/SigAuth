"""Permission registry Pydantic schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PermissionCreate(BaseModel):
    key: str = Field(..., min_length=8, max_length=120)  # custom.<key>
    display_name: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    category: str = Field(default="custom", min_length=1, max_length=50)


class PermissionResponse(BaseModel):
    id: UUID
    key: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    category: str
    org_id: Optional[UUID] = None
    is_system: bool
    is_wildcard: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class PermissionListResponse(BaseModel):
    data: list[PermissionResponse]
    by_category: dict[str, list[PermissionResponse]]
