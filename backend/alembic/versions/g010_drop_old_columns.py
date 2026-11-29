"""Drop deprecated columns after data migration is verified.

- users.mfa_secret, users.mfa_recovery_codes, users.mfa_recovery_codes_generated_at
- roles.permissions TEXT[] (now in role_permissions join table)

org.settings is kept for now — it still holds access_tier, limits,
verification_status, and billing notification state which will be
decomposed in later work.

Ref: specs/architecture/data-model.md §5 step 9

Revision ID: g010_drop_old_columns
Revises: g009_migrate_org_settings
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "g010_drop_old_columns"
down_revision = "g009_migrate_org_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("users", "mfa_secret")
    op.drop_column("users", "mfa_recovery_codes")
    op.drop_column("users", "mfa_recovery_codes_generated_at")
    op.drop_column("roles", "permissions")


def downgrade() -> None:
    op.add_column(
        "roles",
        sa.Column(
            "permissions",
            postgresql.ARRAY(sa.Text),
            nullable=True,
            server_default="{}",
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "mfa_recovery_codes_generated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "users",
        sa.Column("mfa_recovery_codes", sa.Text, nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("mfa_secret", sa.Text, nullable=True),
    )
