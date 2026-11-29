"""User model — matches specs/architecture/data-model.md §3."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    email = Column(Text, nullable=False)
    password_hash = Column(Text, nullable=True)  # nullable for passwordless flows
    first_name = Column(Text, nullable=True)
    last_name = Column(Text, nullable=True)
    profile_image_url = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="active")  # active | locked | suspended
    email_verified = Column(Boolean, nullable=False, default=False)
    is_super_admin = Column(Boolean, nullable=False, default=False)
    must_change_password = Column(Boolean, nullable=False, default=False)
    password_reset_required = Column(Boolean, nullable=False, default=False)
    password_changed_at = Column(DateTime(timezone=True), nullable=True)
    password_expires_at = Column(DateTime(timezone=True), nullable=True)
    invited_at = Column(DateTime(timezone=True), nullable=True)
    invitation_expires_at = Column(DateTime(timezone=True), nullable=True)
    mfa_enabled = Column(
        Boolean, nullable=False, default=False
    )  # denormalized flag; details in user_mfa_methods
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = ({"schema": None},)

    # Unique constraint on (org_id, email) added via migration

    # Relationships
    organization = relationship("Organization", back_populates="users")
    group_memberships = relationship("GroupMember", back_populates="user", lazy="selectin")
    tokens = relationship("Token", back_populates="user", lazy="selectin")
    consents = relationship(
        "UserConsent",
        back_populates="user",
        lazy="noload",
        cascade="all, delete-orphan",
    )
    mfa_methods = relationship(
        "UserMfaMethod",
        back_populates="user",
        lazy="noload",
        cascade="all, delete-orphan",
    )
    identities = relationship(
        "UserIdentity",
        back_populates="user",
        lazy="noload",
        cascade="all, delete-orphan",
    )
