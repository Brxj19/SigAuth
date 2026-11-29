"""RS256 signing key model for JWKS rotation."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, Index, Text
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class SigningKey(Base):
    __tablename__ = "signing_keys"
    __table_args__ = (
        Index("idx_signing_keys_status", "status"),
        Index("idx_signing_keys_kid", "kid", unique=True),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kid = Column(Text, nullable=False, unique=True)
    algorithm = Column(Text, nullable=False, default="RS256")
    private_key_pem = Column(Text, nullable=False)
    public_key_pem = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="active")  # active | rotated | revoked
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    rotated_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
