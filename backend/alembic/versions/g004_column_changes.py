"""Column changes: tokens.family_id, users.password_hash nullable,
organizations decompose settings, applications.is_first_party/pkce_required,
audit_log.ip_address/user_agent.

Ref: specs/architecture/data-model.md §5 steps 4-5 + §3
     specs/features/oidc-compliance/spec.md OIDC-02
     specs/features/security-hardening/spec.md SEC-03

Revision ID: g004_column_changes
Revises: g003_add_ondelete_cascades
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "g004_column_changes"
down_revision = "g003_add_ondelete_cascades"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- tokens: add family_id for refresh token rotation ---
    op.add_column(
        "tokens", sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_index("idx_tokens_family", "tokens", ["family_id"])

    # --- users: make password_hash nullable for passwordless flows ---
    op.alter_column("users", "password_hash", existing_type=sa.Text, nullable=True)

    # --- organizations: decompose settings JSON into real columns ---
    op.add_column(
        "organizations",
        sa.Column(
            "allow_social_login", sa.Boolean, nullable=False, server_default="false"
        ),
    )
    op.add_column("organizations", sa.Column("logo_url", sa.Text, nullable=True))
    op.add_column("organizations", sa.Column("primary_color", sa.Text, nullable=True))
    op.add_column(
        "organizations",
        sa.Column("metadata", postgresql.JSONB, nullable=False, server_default="{}"),
    )

    # --- applications: OIDC-02 consent skip + PKCE per-app ---
    op.add_column(
        "applications",
        sa.Column("is_first_party", sa.Boolean, nullable=False, server_default="false"),
    )
    op.add_column(
        "applications",
        sa.Column("pkce_required", sa.Boolean, nullable=False, server_default="false"),
    )

    # --- audit_log: SEC-03/05 request context ---
    op.add_column("audit_log", sa.Column("ip_address", sa.Text, nullable=True))
    op.add_column("audit_log", sa.Column("user_agent", sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column("audit_log", "user_agent")
    op.drop_column("audit_log", "ip_address")

    op.drop_column("applications", "pkce_required")
    op.drop_column("applications", "is_first_party")

    op.drop_column("organizations", "metadata")
    op.drop_column("organizations", "primary_color")
    op.drop_column("organizations", "logo_url")
    op.drop_column("organizations", "allow_social_login")

    op.alter_column("users", "password_hash", existing_type=sa.Text, nullable=False)

    op.drop_index("idx_tokens_family", table_name="tokens")
    op.drop_column("tokens", "family_id")
