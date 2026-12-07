"""Add assignment and resolution history to original catalogue findings."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a6e0b4c92f31"
down_revision = "ea91bc340d72"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ingestion_findings",
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
    )
    op.add_column(
        "ingestion_findings",
        sa.Column(
            "assigned_to",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
    )
    op.add_column(
        "ingestion_findings",
        sa.Column("resolution_comment", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "ingestion_findings",
        sa.Column(
            "resolved_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
    )
    op.add_column("ingestion_findings", sa.Column("resolved_at", sa.DateTime(timezone=True)))
    op.create_index(
        "ix_ingestion_findings_status_created", "ingestion_findings", ["status", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_ingestion_findings_status_created", table_name="ingestion_findings")
    op.drop_column("ingestion_findings", "resolved_at")
    op.drop_column("ingestion_findings", "resolved_by")
    op.drop_column("ingestion_findings", "resolution_comment")
    op.drop_column("ingestion_findings", "assigned_to")
    op.drop_column("ingestion_findings", "status")
