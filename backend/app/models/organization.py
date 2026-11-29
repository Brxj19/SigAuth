"""Organization model — matches specs/architecture/data-model.md §3."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False, unique=True)
    slug = Column(Text, nullable=False, unique=True)
    display_name = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="active")  # active | suspended | deleted
    allow_social_login = Column(Boolean, nullable=False, default=False)
    logo_url = Column(Text, nullable=True)
    primary_color = Column(Text, nullable=True)
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)
    settings = Column(JSONB, default=dict)  # kept for backward compat during migration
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

    # Relationships
    users = relationship("User", back_populates="organization", lazy="selectin")
    applications = relationship("Application", back_populates="organization", lazy="selectin")
    roles = relationship("Role", back_populates="organization", lazy="selectin")
    groups = relationship("Group", back_populates="organization", lazy="selectin")
    security_policy = relationship(
        "OrgSecurityPolicy",
        back_populates="organization",
        uselist=False,
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    subscription = relationship(
        "Subscription", back_populates="organization", uselist=False, lazy="noload"
    )
    identity_providers = relationship(
        "IdentityProvider",
        back_populates="organization",
        lazy="noload",
        cascade="all, delete-orphan",
    )
    webhooks = relationship(
        "Webhook",
        back_populates="organization",
        lazy="noload",
        cascade="all, delete-orphan",
    )
