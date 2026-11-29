"""Seed permissions registry and migrate roles.permissions TEXT[] to
role_permissions join table.

Ref: specs/architecture/data-model.md §8 — permission migration steps 1-2

Revision ID: g006_seed_perms
Revises: g005_check_constraints
Create Date: 2026-11-29
"""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "g006_seed_perms"
down_revision = "g005_check_constraints"
branch_labels = None
depends_on = None

# Old colon-notation → new dot-notation mapping
_PERM_MIGRATION_MAP = {
    "org:read": "org.read",
    "org:update": "org.update",
    "user:create": "org.users.create",
    "user:read": "org.users.read",
    "user:update": "org.users.update",
    "user:delete": "org.users.delete",
    "user:reset_password": "org.users.reset_password",
    "app:create": "org.apps.create",
    "app:read": "org.apps.read",
    "app:update": "org.apps.update",
    "app:delete": "org.apps.delete",
    "app:group:assign": "org.apps.groups.assign",
    "app:group:update": "org.apps.groups.update",
    "group:create": "org.groups.create",
    "group:read": "org.groups.read",
    "group:update": "org.groups.update",
    "group:delete": "org.groups.delete",
    "group:member:add": "org.groups.members.add",
    "group:member:remove": "org.groups.members.remove",
    "group:role:assign": "org.groups.roles.assign",
    "group:role:update": "org.groups.roles.update",
    "role:create": "org.roles.create",
    "role:read": "org.roles.read",
    "role:update": "org.roles.update",
    "audit:read": "org.audit.read",
    "auth:login": "auth.login",
}

# System permissions to seed — spec §8 registry
_SYSTEM_PERMISSIONS = [
    ("org.read", "Read Org Settings", "org"),
    ("org.update", "Update Org Settings", "org"),
    ("org.users.create", "Create Users", "users"),
    ("org.users.read", "List/View Users", "users"),
    ("org.users.update", "Update User Profiles", "users"),
    ("org.users.delete", "Delete Users", "users"),
    ("org.users.reset_password", "Reset User Passwords", "users"),
    ("org.apps.create", "Create Applications", "apps"),
    ("org.apps.read", "List/View Applications", "apps"),
    ("org.apps.update", "Update Applications", "apps"),
    ("org.apps.delete", "Delete Applications", "apps"),
    ("org.apps.groups.assign", "Assign Groups to Apps", "apps"),
    ("org.apps.groups.update", "Update App Group Assignments", "apps"),
    ("org.groups.create", "Create Groups", "groups"),
    ("org.groups.read", "List/View Groups", "groups"),
    ("org.groups.update", "Update Groups", "groups"),
    ("org.groups.delete", "Delete Groups", "groups"),
    ("org.groups.members.add", "Add Group Members", "groups"),
    ("org.groups.members.remove", "Remove Group Members", "groups"),
    ("org.groups.roles.assign", "Assign Roles to Groups", "groups"),
    ("org.groups.roles.update", "Update Group Role Assignments", "groups"),
    ("org.roles.create", "Create Roles", "roles"),
    ("org.roles.read", "List/View Roles", "roles"),
    ("org.roles.update", "Update Roles", "roles"),
    ("org.audit.read", "View Audit Logs", "audit"),
    ("org.audit.export", "Export Audit Logs", "audit"),
    ("org.webhooks.create", "Create Webhooks", "webhooks"),
    ("org.webhooks.read", "View Webhooks", "webhooks"),
    ("org.webhooks.update", "Update Webhooks", "webhooks"),
    ("org.webhooks.delete", "Delete Webhooks", "webhooks"),
    ("org.billing.read", "View Billing", "billing"),
    ("org.billing.manage", "Manage Billing", "billing"),
    ("org.settings.security", "Manage Security Policies", "org"),
    ("auth.login", "Authenticate", "auth"),
]


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Seed the permissions registry
    perm_key_to_id: dict[str, str] = {}
    for key, display_name, category in _SYSTEM_PERMISSIONS:
        perm_id = str(uuid.uuid4())
        perm_key_to_id[key] = perm_id
        conn.execute(
            sa.text(
                "INSERT INTO permissions (id, key, display_name, category, is_system, created_at) "
                "VALUES (:id, :key, :display_name, :category, true, now()) "
                "ON CONFLICT (key) DO NOTHING"
            ),
            {
                "id": perm_id,
                "key": key,
                "display_name": display_name,
                "category": category,
            },
        )

    # Reload IDs in case ON CONFLICT skipped some
    rows = conn.execute(sa.text("SELECT id, key FROM permissions")).fetchall()
    perm_key_to_id = {row[1]: str(row[0]) for row in rows}

    # 2. Migrate roles.permissions TEXT[] → role_permissions join table
    roles = conn.execute(
        sa.text("SELECT id, permissions FROM roles WHERE permissions IS NOT NULL")
    ).fetchall()

    for role_id, old_perms in roles:
        if not old_perms:
            continue
        for old_perm in old_perms:
            new_key = _PERM_MIGRATION_MAP.get(old_perm)
            if not new_key:
                continue
            perm_id = perm_key_to_id.get(new_key)
            if not perm_id:
                continue
            conn.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id, effect) "
                    "VALUES (:role_id, :perm_id, 'allow') "
                    "ON CONFLICT (role_id, permission_id) DO NOTHING"
                ),
                {"role_id": str(role_id), "perm_id": perm_id},
            )


def downgrade() -> None:
    op.execute("DELETE FROM role_permissions")
    op.execute("DELETE FROM permissions WHERE is_system = true")
