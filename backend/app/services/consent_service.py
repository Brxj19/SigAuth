"""Consent service: check, record, and revoke user consent for OIDC applications."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_consent import UserConsent


async def get_active_consent(
    db: AsyncSession,
    user_id: UUID,
    application_id: UUID,
) -> Optional[UserConsent]:
    """Return active (non-revoked, non-expired) consent for user+app, or None."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(UserConsent).where(
            UserConsent.user_id == user_id,
            UserConsent.application_id == application_id,
            UserConsent.revoked_at.is_(None),
        )
    )
    consent = result.scalar_one_or_none()
    if consent and consent.expires_at and consent.expires_at < now:
        return None
    return consent


def consent_covers_scopes(consent: UserConsent, requested_scopes: list[str]) -> bool:
    """Check whether the existing consent covers all requested scopes."""
    granted = set(consent.scopes or [])
    return set(requested_scopes).issubset(granted)


async def record_consent(
    db: AsyncSession,
    user_id: UUID,
    application_id: UUID,
    org_id: UUID,
    scopes: list[str],
) -> UserConsent:
    """Create or update consent record for user+app with the granted scopes."""
    result = await db.execute(
        select(UserConsent).where(
            UserConsent.user_id == user_id,
            UserConsent.application_id == application_id,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        merged = sorted(set(existing.scopes or []) | set(scopes))
        existing.scopes = merged
        existing.granted_at = datetime.now(timezone.utc)
        existing.revoked_at = None
        existing.expires_at = None
        await db.flush()
        return existing

    consent = UserConsent(
        user_id=user_id,
        application_id=application_id,
        org_id=org_id,
        scopes=sorted(scopes),
    )
    db.add(consent)
    await db.flush()
    return consent


async def revoke_consent(
    db: AsyncSession,
    user_id: UUID,
    application_id: UUID,
) -> bool:
    """Revoke consent for a user+app. Returns True if a consent was found and revoked."""
    result = await db.execute(
        select(UserConsent).where(
            UserConsent.user_id == user_id,
            UserConsent.application_id == application_id,
            UserConsent.revoked_at.is_(None),
        )
    )
    consent = result.scalar_one_or_none()
    if not consent:
        return False
    consent.revoked_at = datetime.now(timezone.utc)
    await db.flush()
    return True
