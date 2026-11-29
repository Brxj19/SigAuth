"""Permission registry model — matches specs/architecture/data-model.md §8."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class Permission(Base):
    __tablename__ = "permissions"
    __table_args__ = (
        Index(
            "uq_permissions_system_key",
            "key",
            unique=True,
            postgresql_where=text("org_id IS NULL"),
        ),
        Index(
            "uq_permissions_org_key",
            "org_id",
            "key",
            unique=True,
            postgresql_where=text("org_id IS NOT NULL"),
        ),
        CheckConstraint(
            "(is_system = true AND org_id IS NULL) OR (is_system = false AND org_id IS NOT NULL)",
            name="ck_permissions_system_org_consistency",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key = Column(Text, nullable=False)  # e.g. "org.users.create" or "custom.invoices.approve"
    display_name = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    category = Column(
        Text, nullable=False
    )  # org, users, apps, groups, roles, audit, billing, webhooks, custom
    org_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
    )  # NULL = system permission, non-NULL = org-custom
    is_system = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
