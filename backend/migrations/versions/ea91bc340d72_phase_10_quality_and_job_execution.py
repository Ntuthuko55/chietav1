"""Persist governance quality findings and durable job execution state."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "ea91bc340d72"
down_revision = "df47a910c6b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "governance_dictionary_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "entry_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("governance_dictionary_entries.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_governance_dictionary_history_entry",
        "governance_dictionary_history",
        ["entry_id", "created_at"],
    )
    op.create_table(
        "governance_quality_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "dataset_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dataset_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "triggered_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("rules_evaluated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("issues_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_governance_quality_runs_dataset",
        "governance_quality_runs",
        ["dataset_id", "started_at"],
    )
    op.create_table(
        "governance_quality_issues",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("governance_quality_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("governance_quality_rules.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "column_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dataset_columns.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("issue_code", sa.String(48), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("affected_records", sa.Integer()),
        sa.Column(
            "assigned_to",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("resolution_comment", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "resolved_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_governance_quality_issues_status", "governance_quality_issues", ["status", "created_at"]
    )
    op.create_table(
        "governance_integration_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("governance_data_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("operation", sa.String(24), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "attempted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_governance_integration_history",
        "governance_integration_executions",
        ["source_id", "attempted_at"],
    )
    op.create_table(
        "governance_worker_heartbeats",
        sa.Column("worker_id", sa.String(120), primary_key=True),
        sa.Column(
            "last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.add_column("governance_job_definitions", sa.Column("interval_seconds", sa.Integer()))
    op.add_column(
        "governance_job_definitions", sa.Column("next_run_at", sa.DateTime(timezone=True))
    )
    op.add_column(
        "governance_job_definitions",
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
    )
    op.add_column(
        "governance_job_definitions",
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
        ),
    )
    op.add_column(
        "governance_job_runs",
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
        ),
    )
    op.add_column(
        "governance_job_runs", sa.Column("result", sa.JSON(), nullable=False, server_default="{}")
    )


def downgrade() -> None:
    op.drop_column("governance_job_runs", "result")
    op.drop_column("governance_job_runs", "dataset_id")
    op.drop_column("governance_job_definitions", "dataset_id")
    op.drop_column("governance_job_definitions", "max_attempts")
    op.drop_column("governance_job_definitions", "next_run_at")
    op.drop_column("governance_job_definitions", "interval_seconds")
    op.drop_index(
        "ix_governance_integration_history", table_name="governance_integration_executions"
    )
    op.drop_table("governance_integration_executions")
    op.drop_table("governance_worker_heartbeats")
    op.drop_index("ix_governance_quality_issues_status", table_name="governance_quality_issues")
    op.drop_table("governance_quality_issues")
    op.drop_index("ix_governance_quality_runs_dataset", table_name="governance_quality_runs")
    op.drop_table("governance_quality_runs")
    op.drop_index(
        "ix_governance_dictionary_history_entry", table_name="governance_dictionary_history"
    )
    op.drop_table("governance_dictionary_history")
