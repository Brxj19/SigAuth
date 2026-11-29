"""Role inheritance model — matches specs/architecture/data-model.md §8."""

from sqlalchemy import CheckConstraint, Column, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class RoleInheritance(Base):
    __tablename__ = "role_inheritance"
    __table_args__ = (CheckConstraint("role_id != parent_role_id", name="ck_no_self_inheritance"),)

    role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    parent_role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
