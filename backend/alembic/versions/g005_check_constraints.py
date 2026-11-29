"""Add CHECK constraints on status and type columns.

Ref: specs/architecture/data-model.md §5 step 10

Revision ID: g005_check_constraints
Revises: g004_column_changes
Create Date: 2026-11-29
"""

from alembic import op

revision = "g005_check_constraints"
down_revision = "g004_column_changes"
branch_labels = None
depends_on = None

_CHECKS = [
    ("organizations", "ck_org_status", "status IN ('active', 'suspended', 'deleted')"),
    ("users", "ck_user_status", "status IN ('active', 'locked', 'suspended')"),
    (
        "applications",
        "ck_app_type",
        "app_type IN ('web', 'spa', 'native', 'm2m', 'agent')",
    ),
    ("applications", "ck_app_status", "status IN ('active', 'inactive', 'deleted')"),
    (
        "tokens",
        "ck_token_type",
        "token_type IN ('id', 'access', 'refresh', 'delegation')",
    ),
    (
        "subscriptions",
        "ck_sub_status",
        "status IN ('active', 'trialing', 'past_due', 'canceled', 'expired')",
    ),
    (
        "payments",
        "ck_payment_status",
        "status IN ('pending', 'succeeded', 'failed', 'refunded')",
    ),
    (
        "user_mfa_methods",
        "ck_mfa_method",
        "method_type IN ('totp', 'webauthn', 'sms', 'recovery_codes')",
    ),
    (
        "identity_providers",
        "ck_idp_type",
        "type IN ('google', 'github', 'microsoft', 'saml', 'oidc')",
    ),
    (
        "webhook_deliveries",
        "ck_webhook_status",
        "status IN ('pending', 'delivered', 'failed', 'dead')",
    ),
    (
        "signing_keys",
        "ck_signing_key_status",
        "status IN ('active', 'rotated', 'revoked')",
    ),
    ("role_permissions", "ck_permission_effect", "effect IN ('allow', 'deny')"),
]


def upgrade() -> None:
    for table, name, expr in _CHECKS:
        op.create_check_constraint(name, table, expr)


def downgrade() -> None:
    for table, name, _ in reversed(_CHECKS):
        op.drop_constraint(name, table, type_="check")
