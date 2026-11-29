"""Align org_security_policies defaults with SEC-05c (12h session) and SEC-08 (NIST SP 800-63B).

Revision ID: g014_security_policy_defaults
Revises: g013_audit_log_immutability
Create Date: 2026-11-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "g014_security_policy_defaults"
down_revision: Union[str, None] = "g013_audit_log_immutability"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "org_security_policies",
        "session_lifetime_seconds",
        server_default=sa.text("43200"),
        existing_type=sa.Integer(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_uppercase",
        server_default=sa.text("false"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_number",
        server_default=sa.text("false"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_special",
        server_default=sa.text("false"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
    # Upgrade existing rows still holding the legacy untouched g009 defaults
    op.execute(
        """
        UPDATE org_security_policies
        SET session_lifetime_seconds = 43200
        WHERE session_lifetime_seconds = 3600;
        """
    )
    op.execute(
        """
        UPDATE org_security_policies
        SET password_require_uppercase = false,
            password_require_number = false,
            password_require_special = false
        WHERE password_require_uppercase = true
          AND password_require_number = true
          AND password_require_special = true;
        """
    )


def downgrade() -> None:
    op.alter_column(
        "org_security_policies",
        "session_lifetime_seconds",
        server_default=sa.text("3600"),
        existing_type=sa.Integer(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_uppercase",
        server_default=sa.text("true"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_number",
        server_default=sa.text("true"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
    op.alter_column(
        "org_security_policies",
        "password_require_special",
        server_default=sa.text("true"),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )
