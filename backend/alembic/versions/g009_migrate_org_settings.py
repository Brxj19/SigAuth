"""Migrate org settings from JSON to real columns + org_security_policies.

Ref: specs/architecture/data-model.md §5 step 8

Revision ID: g009_migrate_org_settings
Revises: g008_migrate_mfa_data
Create Date: 2026-11-29
"""

import sqlalchemy as sa

from alembic import op

revision = "g009_migrate_org_settings"
down_revision = "g008_migrate_mfa_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    orgs = conn.execute(
        sa.text("SELECT id, settings FROM organizations WHERE settings IS NOT NULL")
    ).fetchall()

    for org_id, settings_json in orgs:
        if not isinstance(settings_json, dict):
            continue

        # Promote allow_social_login to real column (already added in g004)
        allow_social = bool(settings_json.get("allow_social_login", False))
        conn.execute(
            sa.text(
                "UPDATE organizations SET allow_social_login = :val "
                "WHERE id = :org_id"
            ),
            {"val": allow_social, "org_id": str(org_id)},
        )

        # Create org_security_policies row
        enforce_mfa = bool(settings_json.get("enforce_mfa", False))
        session_lifetime = int(
            settings_json.get("session_lifetime_seconds", 3600)
        )
        require_email = bool(
            settings_json.get("require_email_verification", True)
        )

        conn.execute(
            sa.text(
                "INSERT INTO org_security_policies "
                "(org_id, enforce_mfa, session_lifetime_seconds, "
                "require_email_verification, updated_at) "
                "VALUES (:org_id, :enforce_mfa, :session_lifetime, "
                ":require_email, now()) "
                "ON CONFLICT (org_id) DO UPDATE SET "
                "enforce_mfa = EXCLUDED.enforce_mfa, "
                "session_lifetime_seconds = EXCLUDED.session_lifetime_seconds, "
                "require_email_verification = "
                "EXCLUDED.require_email_verification, "
                "updated_at = now()"
            ),
            {
                "org_id": str(org_id),
                "enforce_mfa": enforce_mfa,
                "session_lifetime": session_lifetime,
                "require_email": require_email,
            },
        )


def downgrade() -> None:
    op.execute("DELETE FROM org_security_policies")
