"""User MFA method model — matches specs/architecture/data-model.md §3."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class UserMfaMethod(Base):
    __tablename__ = "user_mfa_methods"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    method_type = Column(Text, nullable=False)  # totp | webauthn | sms | recovery_codes
    secret = Column(
        Text, nullable=True
    )  # encrypted — TOTP secret, WebAuthn credential, phone number
    metadata_ = Column(
        "metadata", JSONB, nullable=True
    )  # device name, public key, transports, etc.
    is_default = Column(Boolean, nullable=False, default=False)
    verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="mfa_methods")
