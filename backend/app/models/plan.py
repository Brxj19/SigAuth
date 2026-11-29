"""Plan model — matches specs/architecture/data-model.md §3."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Plan(Base):
    __tablename__ = "plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False, unique=True)  # free, starter, professional, enterprise
    display_name = Column(Text, nullable=False)
    max_users = Column(Integer, nullable=True)  # NULL = unlimited
    max_applications = Column(Integer, nullable=True)  # NULL = unlimited
    features = Column(ARRAY(Text), nullable=False, default=list)
    price_monthly_cents = Column(Integer, nullable=False, default=0)
    price_annual_cents = Column(Integer, nullable=False, default=0)
    currency = Column(Text, nullable=False, default="USD")
    is_public = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    subscriptions = relationship("Subscription", back_populates="plan", lazy="noload")
