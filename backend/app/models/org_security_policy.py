"""Per-org security policy — matches specs/architecture/data-model.md §3."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class OrgSecurityPolicy(Base):
    __tablename__ = "org_security_policies"

    org_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # MFA policy
    enforce_mfa = Column(Boolean, nullable=False, default=False)
    allowed_mfa_methods = Column(ARRAY(Text), nullable=False, default=lambda: ["totp"])

    # Password policy (NIST SP 800-63B defaults: length + breach check)
    password_min_length = Column(Integer, nullable=False, default=8)
    password_require_uppercase = Column(Boolean, nullable=False, default=False)
    password_require_number = Column(Boolean, nullable=False, default=False)
    password_require_special = Column(Boolean, nullable=False, default=False)
    password_max_age_days = Column(Integer, nullable=False, default=90)
    password_history_count = Column(Integer, nullable=False, default=0)

    # Session policy (12 hours default absolute lifetime per SEC-05c)
    session_lifetime_seconds = Column(Integer, nullable=False, default=43200)
    max_failed_login_attempts = Column(Integer, nullable=False, default=5)
    lockout_duration_seconds = Column(Integer, nullable=False, default=900)

    # Network policy
    ip_allowlist = Column(ARRAY(Text), nullable=True)

    # Verification
    require_email_verification = Column(Boolean, nullable=False, default=True)

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    organization = relationship("Organization", back_populates="security_policy")
