"""Application Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional
from urllib.parse import urlparse
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.group import GroupResponse

_FORBIDDEN_REDIRECT_SCHEMES = frozenset({"javascript", "data", "vbscript", "file", "blob"})


def _validate_redirect_uri_list(uris: list[str]) -> list[str]:
    validated: list[str] = []
    for raw in uris:
        uri = str(raw).strip()
        parsed = urlparse(uri)
        scheme = (parsed.scheme or "").lower()
        if not scheme or scheme in _FORBIDDEN_REDIRECT_SCHEMES:
            raise ValueError(f"Unsupported or unsafe redirect URI scheme: '{scheme or 'empty'}'")
        if scheme in {"http", "https"} and not parsed.netloc:
            raise ValueError("HTTP/HTTPS redirect URIs must include a valid host")
        if parsed.fragment:
            raise ValueError("Redirect URIs must not contain URL fragments (#...)")
        validated.append(uri)
    return validated


class ApplicationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    app_type: str = Field(..., pattern=r"^(web|spa|native|m2m)$")
    redirect_uris: list[str] = Field(default_factory=list)
    post_logout_redirect_uris: list[str] = Field(default_factory=list)
    allowed_scopes: list[str] = Field(default=["openid", "profile", "email"])
    logo_url: Optional[str] = None
    id_token_lifetime: int = Field(default=3600, ge=300, le=86400)
    access_token_lifetime: int = Field(default=3600, ge=300, le=86400)
    refresh_token_enabled: bool = False
    require_explicit_role_mappings: bool = False

    @field_validator("redirect_uris", "post_logout_redirect_uris")
    @classmethod
    def check_redirect_uris(cls, value: list[str]) -> list[str]:
        return _validate_redirect_uri_list(value)


class ApplicationUpdate(BaseModel):
    name: Optional[str] = None
    redirect_uris: Optional[list[str]] = None
    post_logout_redirect_uris: Optional[list[str]] = None
    allowed_scopes: Optional[list[str]] = None
    id_token_lifetime: Optional[int] = Field(default=None, ge=300, le=86400)
    access_token_lifetime: Optional[int] = Field(default=None, ge=300, le=86400)
    refresh_token_enabled: Optional[bool] = None
    require_explicit_role_mappings: Optional[bool] = None
    logo_url: Optional[str] = None

    @field_validator("redirect_uris", "post_logout_redirect_uris")
    @classmethod
    def check_redirect_uris(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        return _validate_redirect_uri_list(value)


class ApplicationResponse(BaseModel):
    id: UUID
    org_id: UUID
    name: str
    client_id: str
    app_type: str
    redirect_uris: list[str]
    post_logout_redirect_uris: list[str]
    allowed_scopes: list[str]
    logo_url: Optional[str] = None
    status: str
    id_token_lifetime: int
    access_token_lifetime: Optional[int] = None
    refresh_token_enabled: bool
    require_explicit_role_mappings: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApplicationCreateResponse(ApplicationResponse):
    client_secret: Optional[str] = None  # Only returned ONCE on creation


class ApplicationListResponse(BaseModel):
    data: list[ApplicationResponse]
    pagination: dict[str, Any]


class ApplicationGroupAssignRequest(BaseModel):
    group_ids: list[UUID] = Field(default_factory=list, min_length=1)


class ApplicationGroupListResponse(BaseModel):
    data: list[GroupResponse]


class ApplicationRoleMappingCreate(BaseModel):
    source_group_id: Optional[UUID] = None
    source_role_id: Optional[UUID] = None
    app_role: str = Field(..., min_length=1, max_length=200)

    @model_validator(mode="after")
    def _validate_xor(self):
        if bool(self.source_group_id) == bool(self.source_role_id):
            raise ValueError("Provide exactly one of source_group_id or source_role_id")
        return self


class ApplicationRoleMappingResponse(BaseModel):
    id: UUID
    application_id: UUID
    source_type: str  # "group" | "role" (derived from which FK is set)
    source_group_id: Optional[UUID] = None
    source_role_id: Optional[UUID] = None
    source_name: Optional[str] = None
    app_role: str
    created_at: datetime
    updated_at: datetime


class ApplicationRoleMappingListResponse(BaseModel):
    data: list[ApplicationRoleMappingResponse]


class ApplicationAllowedPermissionsUpdate(BaseModel):
    permissions: list[str] = Field(default_factory=list)


class ApplicationAllowedPermissionsResponse(BaseModel):
    application_id: UUID
    permissions: list[str]


class RotateSecretResponse(BaseModel):
    client_id: str
    client_secret: str  # Only returned ONCE
