"""Permission registry partial unique indexes, wildcard seeds, and same-org role inheritance guard.

Ref: specs/architecture/data-model.md §8, specs/DECISIONS.md §2.4 & §2.6

Revision ID: g011_perm_registry_constraints
Revises: g010_drop_old_columns
Create Date: 2026-11-29
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "g011_perm_registry_constraints"
down_revision = "g010_drop_old_columns"
branch_labels = None
depends_on = None

_ADDITIONAL_SYSTEM_PERMISSIONS = [
    ("org.roles.delete", "Delete Roles", "roles"),
    ("*", "Global Wildcard (Platform Admin)", "platform"),
    ("org.*", "All Organization Permissions", "org"),
    ("org.users.*", "All User Permissions", "users"),
    ("org.apps.*", "All Application Permissions", "apps"),
    ("org.groups.*", "All Group Permissions", "groups"),
    ("org.roles.*", "All Role Permissions", "roles"),
    ("org.audit.*", "All Audit Permissions", "audit"),
    ("org.billing.*", "All Billing Permissions", "billing"),
    ("org.webhooks.*", "All Webhook Permissions", "webhooks"),
    ("custom.*", "All Custom Org Permissions", "custom"),
]


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Replace global UNIQUE(key) with tenant-aware partial unique indexes
    op.drop_constraint("permissions_key_key", "permissions", type_="unique")
    op.create_index(
        "uq_permissions_system_key",
        "permissions",
        ["key"],
        unique=True,
        postgresql_where=sa.text("org_id IS NULL"),
    )
    op.create_index(
        "uq_permissions_org_key",
        "permissions",
        ["org_id", "key"],
        unique=True,
        postgresql_where=sa.text("org_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_permissions_system_org_consistency",
        "permissions",
        "(is_system = true AND org_id IS NULL) OR (is_system = false AND org_id IS NOT NULL)",
    )

    # 2. Seed org.roles.delete and wildcard system permissions
    for key, display_name, category in _ADDITIONAL_SYSTEM_PERMISSIONS:
        existing = conn.execute(
            sa.text("SELECT id FROM permissions WHERE key = :key AND org_id IS NULL"),
            {"key": key},
        ).fetchone()
        if not existing:
            conn.execute(
                sa.text(
                    "INSERT INTO permissions (id, key, display_name, category, org_id, is_system) "
                    "VALUES (:id, :key, :display_name, :category, NULL, true)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "key": key,
                    "display_name": display_name,
                    "category": category,
                },
            )

    # 2b. Backfill existing system org:admin roles with org.* and custom.* wildcards
    conn.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id, effect)
            SELECT r.id, p.id, 'allow'
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.is_system = true
              AND r.name = 'org:admin'
              AND p.org_id IS NULL
              AND p.key IN ('org.*', 'custom.*')
            ON CONFLICT (role_id, permission_id) DO NOTHING
            """
        )
    )

    # 3. Enforce same-org role inheritance at the DB layer
    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_role_inheritance_same_org()
        RETURNS TRIGGER AS $$
        DECLARE
            child_org UUID;
            parent_org UUID;
        BEGIN
            SELECT org_id INTO child_org FROM roles WHERE id = NEW.role_id;
            SELECT org_id INTO parent_org FROM roles WHERE id = NEW.parent_role_id;
            IF child_org IS NULL OR parent_org IS NULL OR child_org <> parent_org THEN
                RAISE EXCEPTION 'role_inheritance requires child and parent roles in the same organization';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_role_inheritance_same_org
        BEFORE INSERT OR UPDATE ON role_inheritance
        FOR EACH ROW
        EXECUTE FUNCTION check_role_inheritance_same_org();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_role_inheritance_same_org ON role_inheritance;")
    op.execute("DROP FUNCTION IF EXISTS check_role_inheritance_same_org();")

    conn = op.get_bind()
    keys = [k for k, _, _ in _ADDITIONAL_SYSTEM_PERMISSIONS]
    conn.execute(
        sa.text("DELETE FROM permissions WHERE org_id IS NULL AND key = ANY(:keys)"),
        {"keys": keys},
    )

    op.drop_constraint("ck_permissions_system_org_consistency", "permissions", type_="check")
    op.drop_index("uq_permissions_org_key", table_name="permissions")
    op.drop_index("uq_permissions_system_key", table_name="permissions")
    op.create_unique_constraint("permissions_key_key", "permissions", ["key"])
