"""Add missing ondelete CASCADE on FK constraints.

Ref: specs/architecture/data-model.md §2.5

Revision ID: g003_add_ondelete_cascades
Revises: g002_add_missing_indexes
Create Date: 2026-11-29
"""

from alembic import op

revision = "g003_add_ondelete_cascades"
down_revision = "g002_add_missing_indexes"
branch_labels = None
depends_on = None

# (table, constraint_name, column, ref_table, ondelete)
_FK_FIXES = [
    ("users", "users_org_id_fkey", "org_id", "organizations", "CASCADE"),
    ("tokens", "tokens_user_id_fkey", "user_id", "users", "CASCADE"),
    ("tokens", "tokens_org_id_fkey", "org_id", "organizations", "CASCADE"),
    (
        "authorization_codes",
        "authorization_codes_user_id_fkey",
        "user_id",
        "users",
        "CASCADE",
    ),
    (
        "authorization_codes",
        "authorization_codes_org_id_fkey",
        "org_id",
        "organizations",
        "CASCADE",
    ),
    (
        "password_reset_tokens",
        "password_reset_tokens_user_id_fkey",
        "user_id",
        "users",
        "CASCADE",
    ),
    ("applications", "applications_org_id_fkey", "org_id", "organizations", "CASCADE"),
    ("roles", "roles_org_id_fkey", "org_id", "organizations", "CASCADE"),
    ("audit_log", "audit_log_org_id_fkey", "org_id", "organizations", "SET NULL"),
]


def upgrade() -> None:
    for table, fk_name, col, ref_table, ondelete in _FK_FIXES:
        op.drop_constraint(fk_name, table, type_="foreignkey")
        op.create_foreign_key(
            fk_name, table, ref_table, [col], ["id"], ondelete=ondelete
        )


def downgrade() -> None:
    for table, fk_name, col, ref_table, _ in reversed(_FK_FIXES):
        op.drop_constraint(fk_name, table, type_="foreignkey")
        op.create_foreign_key(fk_name, table, ref_table, [col], ["id"])
