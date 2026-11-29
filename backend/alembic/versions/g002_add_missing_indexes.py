"""Add missing indexes on existing tables.

Ref: specs/architecture/data-model.md §2.4

Revision ID: g002_add_missing_indexes
Revises: g001_add_new_tables
Create Date: 2026-11-29
"""

from alembic import op

revision = "g002_add_missing_indexes"
down_revision = "g001_add_new_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("idx_users_org_email", "users", ["org_id", "email"], unique=True)
    op.create_index("idx_users_org_status", "users", ["org_id", "status"])
    op.create_index(
        "idx_tokens_user_type_revoked", "tokens", ["user_id", "token_type", "revoked"]
    )
    op.create_index("idx_tokens_expires", "tokens", ["expires_at"])
    op.create_index("idx_authcodes_expires", "authorization_codes", ["expires_at"])
    op.create_index("idx_notifications_user_read", "notifications", ["user_id", "read"])


def downgrade() -> None:
    op.drop_index("idx_notifications_user_read", table_name="notifications")
    op.drop_index("idx_authcodes_expires", table_name="authorization_codes")
    op.drop_index("idx_tokens_expires", table_name="tokens")
    op.drop_index("idx_tokens_user_type_revoked", table_name="tokens")
    op.drop_index("idx_users_org_status", table_name="users")
    op.drop_index("idx_users_org_email", table_name="users")
