"""Enforce audit_log immutability at the database layer (blocks DELETE, TRUNCATE, and non-FK UPDATE).

Allows only PostgreSQL FK `ON DELETE SET NULL` updates on `org_id` when all other columns remain unchanged.

Ref: specs/architecture/data-model.md §6 & AGENTS.md Core Invariant #7

Revision ID: g013_audit_log_immutability
Revises: g012_app_role_mappings_uuid_fks
Create Date: 2026-11-29
"""

from alembic import op

revision = "g013_audit_log_immutability"
down_revision = "g012_app_role_mappings_uuid_fks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_audit_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                IF OLD.org_id IS NOT NULL
                   AND NEW.org_id IS NULL
                   AND NEW.id = OLD.id
                   AND NEW.actor_id IS NOT DISTINCT FROM OLD.actor_id
                   AND NEW.actor_type = OLD.actor_type
                   AND NEW.event_type = OLD.event_type
                   AND NEW.resource_type IS NOT DISTINCT FROM OLD.resource_type
                   AND NEW.resource_id IS NOT DISTINCT FROM OLD.resource_id
                   AND NEW.metadata IS NOT DISTINCT FROM OLD.metadata
                   AND NEW.created_at = OLD.created_at THEN
                    RETURN NEW;
                END IF;
            END IF;
            RAISE EXCEPTION 'audit_log is immutable: % is not permitted', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_prevent_audit_mutation
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW
        EXECUTE FUNCTION prevent_audit_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_prevent_audit_truncate
        BEFORE TRUNCATE ON audit_log
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_audit_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_prevent_audit_truncate ON audit_log;")
    op.execute("DROP TRIGGER IF EXISTS trg_prevent_audit_mutation ON audit_log;")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_mutation();")
