"""Application-specific source-to-role mapping model (UUID FK-backed)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class ApplicationRoleMapping(Base):
    __tablename__ = "application_role_mappings"
    __table_args__ = (
        CheckConstraint(
            "(source_group_id IS NOT NULL AND source_role_id IS NULL) OR "
            "(source_group_id IS NULL AND source_role_id IS NOT NULL)",
            name="ck_app_role_mapping_source_xor",
        ),
        Index(
            "uq_app_role_mapping_group",
            "application_id",
            "source_group_id",
            "app_role",
            unique=True,
            postgresql_where=text("source_group_id IS NOT NULL"),
        ),
        Index(
            "uq_app_role_mapping_role",
            "application_id",
            "source_role_id",
            "app_role",
            unique=True,
            postgresql_where=text("source_role_id IS NOT NULL"),
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id = Column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_group_id = Column(
        UUID(as_uuid=True),
        ForeignKey("groups.id", ondelete="CASCADE"),
        nullable=True,
    )
    source_role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        nullable=True,
    )
    app_role = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    application = relationship("Application", back_populates="role_mappings")
    source_group = relationship("Group")
    source_role = relationship("Role")
