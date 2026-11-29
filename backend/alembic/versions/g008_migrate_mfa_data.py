"""Migrate MFA data from user columns to user_mfa_methods table.

Ref: specs/architecture/data-model.md §5 step 7

Revision ID: g008_migrate_mfa_data
Revises: g007_migrate_billing_data
Create Date: 2026-11-29
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "g008_migrate_mfa_data"
down_revision = "g007_migrate_billing_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # Migrate users with MFA enabled → user_mfa_methods rows
    users_with_mfa = conn.execute(
        sa.text(
            "SELECT id, mfa_secret, mfa_recovery_codes, "
            "mfa_recovery_codes_generated_at "
            "FROM users WHERE mfa_enabled = true AND mfa_secret IS NOT NULL"
        )
    ).fetchall()

    for user_id, mfa_secret, recovery_codes, recovery_generated_at in users_with_mfa:
        # Create TOTP method
        conn.execute(
            sa.text(
                "INSERT INTO user_mfa_methods "
                "(id, user_id, method_type, secret, is_default, verified, "
                "created_at) "
                "VALUES (:id, :user_id, 'totp', :secret, true, true, now())"
            ),
            {
                "id": str(uuid.uuid4()),
                "user_id": str(user_id),
                "secret": mfa_secret,
            },
        )

        # Create recovery_codes method if present
        if recovery_codes:
            conn.execute(
                sa.text(
                    "INSERT INTO user_mfa_methods "
                    "(id, user_id, method_type, secret, is_default, "
                    "verified, created_at) "
                    "VALUES (:id, :user_id, 'recovery_codes', :secret, "
                    "false, true, :created_at)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "user_id": str(user_id),
                    "secret": recovery_codes,
                    "created_at": recovery_generated_at or sa.func.now(),
                },
            )


def downgrade() -> None:
    op.execute("DELETE FROM user_mfa_methods")
