"""Create the initial TRUSTMESH identity, grant, and audit schema."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Adopt a complete schema previously created by SQLAlchemy create_all.
    # Refuse partial/unrecognized schemas so an upgrade never hides drift.
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())
    managed_tables = {"agents", "grants", "audit_events"}
    present = existing_tables & managed_tables
    if present:
        if present != managed_tables:
            raise RuntimeError("Partial TRUSTMESH schema found; inspect and repair it before migration.")
        required = {
            "agents": {"id", "name", "owner", "description", "capabilities_json", "public_key_b64", "status", "created_at", "revoked_at"},
            "grants": {"id", "agent_id", "resource", "action", "effect", "expires_at", "revoked"},
            "audit_events": {"id", "agent_id", "timestamp", "action", "resource", "decision", "policy_id", "reason", "correlation_id"},
        }
        for table, expected in required.items():
            actual = {column["name"] for column in inspector.get_columns(table)}
            if not expected <= actual:
                raise RuntimeError(f"Existing {table} table does not match the known create_all schema.")
        if "ix_grants_agent_id" not in {idx["name"] for idx in inspector.get_indexes("grants")}:
            op.create_index("ix_grants_agent_id", "grants", ["agent_id"], unique=False)
        audit_indexes = {idx["name"] for idx in inspector.get_indexes("audit_events")}
        if "ix_audit_events_agent_id" not in audit_indexes:
            op.create_index("ix_audit_events_agent_id", "audit_events", ["agent_id"], unique=False)
        if "ix_audit_events_correlation_id" not in audit_indexes:
            op.create_index("ix_audit_events_correlation_id", "audit_events", ["correlation_id"], unique=False)
        return

    op.create_table(
        "agents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("owner", sa.String(length=256), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("capabilities_json", sa.Text(), nullable=False),
        sa.Column("public_key_b64", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "grants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("resource", sa.String(length=256), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("effect", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grants_agent_id", "grants", ["agent_id"], unique=False)
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource", sa.String(length=256), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("policy_id", sa.String(length=36), nullable=True),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("correlation_id", sa.String(length=36), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_agent_id", "audit_events", ["agent_id"], unique=False)
    op.create_index("ix_audit_events_correlation_id", "audit_events", ["correlation_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_events_correlation_id", table_name="audit_events")
    op.drop_index("ix_audit_events_agent_id", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_grants_agent_id", table_name="grants")
    op.drop_table("grants")
    op.drop_table("agents")
