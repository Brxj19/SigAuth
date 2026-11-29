"""Migrate application_role_mappings from stringly-typed source_type/source_value to UUID FKs.

Ref: specs/architecture/data-model.md §8 — application_role_mappings

Revision ID: g012_app_role_mappings_uuid_fks
Revises: g011_perm_registry_constraints
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "g012_app_role_mappings_uuid_fks"
down_revision = "g011_perm_registry_constraints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Add nullable UUID FK columns
    op.add_column(
        "application_role_mappings",
        sa.Column(
            "source_group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("groups.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "application_role_mappings",
        sa.Column(
            "source_role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )

    # 2. Backfill from existing source_type / source_value within the app's org
    conn.execute(
        sa.text(
            """
            UPDATE application_role_mappings arm
            SET source_group_id = g.id
            FROM applications a, groups g
            WHERE arm.application_id = a.id
              AND arm.source_type = 'group'
              AND g.org_id = a.org_id
              AND LOWER(g.name) = LOWER(arm.source_value)
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE application_role_mappings arm
            SET source_role_id = r.id
            FROM applications a, roles r
            WHERE arm.application_id = a.id
              AND arm.source_type = 'role'
              AND r.org_id = a.org_id
              AND LOWER(r.name) = LOWER(arm.source_value)
            """
        )
    )

    # Remove dangling mappings whose group/role no longer exists before enforcing NOT NULL XOR
    conn.execute(
        sa.text(
            """
            DELETE FROM application_role_mappings
            WHERE source_group_id IS NULL AND source_role_id IS NULL
            """
        )
    )

    # Deduplicate any rows that collapsed onto the same FK + app_role (e.g. case variants)
    conn.execute(
        sa.text(
            """
            DELETE FROM application_role_mappings a
            USING application_role_mappings b
            WHERE a.id > b.id
              AND a.application_id = b.application_id
              AND a.app_role = b.app_role
              AND (
                (a.source_group_id IS NOT NULL AND a.source_group_id = b.source_group_id)
                OR (a.source_role_id IS NOT NULL AND a.source_role_id = b.source_role_id)
              )
            """
        )
    )

    # 3. Drop legacy string columns & old unique constraint
    op.drop_constraint(
        "uq_application_role_mapping", "application_role_mappings", type_="unique"
    )
    op.drop_column("application_role_mappings", "source_type")
    op.drop_column("application_role_mappings", "source_value")

    # 4. Enforce XOR check and partial unique indexes (safe for NULL columns)
    op.create_check_constraint(
        "ck_app_role_mapping_source_xor",
        "application_role_mappings",
        "(source_group_id IS NOT NULL AND source_role_id IS NULL) OR "
        "(source_group_id IS NULL AND source_role_id IS NOT NULL)",
    )
    op.create_index(
        "uq_app_role_mapping_group",
        "application_role_mappings",
        ["application_id", "source_group_id", "app_role"],
        unique=True,
        postgresql_where=sa.text("source_group_id IS NOT NULL"),
    )
    op.create_index(
        "uq_app_role_mapping_role",
        "application_role_mappings",
        ["application_id", "source_role_id", "app_role"],
        unique=True,
        postgresql_where=sa.text("source_role_id IS NOT NULL"),
    )
    op.create_index(
        "ix_app_role_mappings_source_group",
        "application_role_mappings",
        ["source_group_id"],
        postgresql_where=sa.text("source_group_id IS NOT NULL"),
    )
    op.create_index(
        "ix_app_role_mappings_source_role",
        "application_role_mappings",
        ["source_role_id"],
        postgresql_where=sa.text("source_role_id IS NOT NULL"),
    )


def downgrade() -> None:
    conn = op.get_bind()

    op.drop_index("ix_app_role_mappings_source_role", table_name="application_role_mappings")
    op.drop_index("ix_app_role_mappings_source_group", table_name="application_role_mappings")
    op.drop_index("uq_app_role_mapping_role", table_name="application_role_mappings")
    op.drop_index("uq_app_role_mapping_group", table_name="application_role_mappings")
    op.drop_constraint(
        "ck_app_role_mapping_source_xor", "application_role_mappings", type_="check"
    )

    op.add_column(
        "application_role_mappings",
        sa.Column("source_type", sa.Text, nullable=True),
    )
    op.add_column(
        "application_role_mappings",
        sa.Column("source_value", sa.Text, nullable=True),
    )

    conn.execute(
        sa.text(
            """
            UPDATE application_role_mappings arm
            SET source_type = 'group', source_value = g.name
            FROM groups g
            WHERE arm.source_group_id = g.id
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE application_role_mappings arm
            SET source_type = 'role', source_value = r.name
            FROM roles r
            WHERE arm.source_role_id = r.id
            """
        )
    )

    op.alter_column("application_role_mappings", "source_type", nullable=False)
    op.alter_column("application_role_mappings", "source_value", nullable=False)
    op.create_unique_constraint(
        "uq_application_role_mapping",
        "application_role_mappings",
        ["application_id", "source_type", "source_value", "app_role"],
    )
    op.drop_column("application_role_mappings", "source_role_id")
    op.drop_column("application_role_mappings", "source_group_id")
