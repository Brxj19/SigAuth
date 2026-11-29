"""User identity model (links users to external IdPs)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class UserIdentity(Base):
    __tablename__ = "user_identities"
    __table_args__ = (
        UniqueConstraint("provider_id", "external_id", name="uq_user_identity_provider_external"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider_id = Column(
        UUID(as_uuid=True),
        ForeignKey("identity_providers.id", ondelete="CASCADE"),
        nullable=False,
    )
    external_id = Column(Text, nullable=False)
    email = Column(Text, nullable=True)
    profile_data = Column(JSONB, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="identities")
    provider = relationship("IdentityProvider", back_populates="user_identities")
