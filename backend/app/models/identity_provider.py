"""Identity provider model (social login + SAML inbound)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class IdentityProvider(Base):
    __tablename__ = "identity_providers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    type = Column(Text, nullable=False)  # google | github | microsoft | saml | oidc
    name = Column(Text, nullable=False)
    client_id = Column(Text, nullable=True)
    client_secret = Column(Text, nullable=True)  # encrypted
    config = Column(JSONB, nullable=True)  # issuer_url, metadata_url, attribute_mapping, etc.
    enabled = Column(Boolean, nullable=False, default=True)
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

    organization = relationship("Organization", back_populates="identity_providers")
    user_identities = relationship(
        "UserIdentity",
        back_populates="provider",
        lazy="noload",
        cascade="all, delete-orphan",
    )
