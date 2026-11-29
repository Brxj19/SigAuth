"""Role-permission grant model (allow/deny) — matches specs/architecture/data-model.md §8."""

from sqlalchemy import Column, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    permission_id = Column(
        UUID(as_uuid=True),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    effect = Column(Text, nullable=False, default="allow")  # allow | deny

    role = relationship("Role", back_populates="role_permissions")
    permission = relationship("Permission")
