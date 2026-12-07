# ruff: noqa: E501
"""Persisted forecasts, risk alerts, scenarios and traceable insights."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "8a2f1c7e4b90"
down_revision = "f2a4b6201d13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forecast_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("financial_year", sa.String(24), nullable=False),
        sa.Column("reporting_period", sa.String(32), nullable=False),
        sa.Column("data_origin", sa.String(24), nullable=False),
        sa.Column(
            "source_dataset_version_ids", postgresql.JSONB(), nullable=False, server_default="[]"
        ),
        sa.Column("input_snapshot", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column(
            "method_version", sa.String(40), nullable=False, server_default="chieta-forecast-v1"
        ),
        sa.Column(
            "triggered_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_forecast_runs_scope_created",
        "forecast_runs",
        ["financial_year", "data_origin", "created_at"],
    )
    op.create_table(
        "forecast_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "forecast_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("indicator_id", sa.String(120), nullable=False),
        sa.Column("indicator_name", sa.Text()),
        sa.Column("programme", sa.String(240)),
        sa.Column("category", sa.String(240)),
        sa.Column("unit_of_measure", sa.String(120)),
        sa.Column("calculation_method", sa.String(64)),
        sa.Column("annual_target", sa.String(80)),
        sa.Column("current_actual", sa.String(80)),
        sa.Column("forecast_value", sa.String(80)),
        sa.Column("achievement_percentage", sa.String(80)),
        sa.Column("shortfall_or_surplus", sa.String(80)),
        sa.Column("forecast_status", sa.String(32), nullable=False),
        sa.Column("method", sa.String(48), nullable=False),
        sa.Column("method_reason", sa.Text(), nullable=False),
        sa.Column("sufficiency", sa.String(32), nullable=False),
        sa.Column("data_completeness", sa.String(80), nullable=False),
        sa.Column("data_quality_status", sa.String(32), nullable=False, server_default="valid"),
        sa.Column("periods_remaining", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("historical_points", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("forecast_points", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("evidence_record_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("evaluation", postgresql.JSONB(), nullable=False, server_default="{}"),
    )
    op.create_index(
        "ix_forecast_results_run_indicator", "forecast_results", ["forecast_run_id", "indicator_id"]
    )
    op.create_index(
        "ix_forecast_results_programme_status", "forecast_results", ["programme", "forecast_status"]
    )
    op.create_table(
        "performance_risk_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "forecast_result_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_results.id", ondelete="SET NULL"),
        ),
        sa.Column("indicator_id", sa.String(120)),
        sa.Column("programme", sa.String(240)),
        sa.Column("risk_type", sa.String(32), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("data_origin", sa.String(24), nullable=False),
        sa.Column("financial_year", sa.String(24), nullable=False),
        sa.Column(
            "identified_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_predictive_risks_origin_created",
        "performance_risk_alerts",
        ["data_origin", "created_at"],
    )
    op.create_table(
        "predictive_scenarios",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("target_type", sa.String(24), nullable=False),
        sa.Column("target_id", sa.String(240), nullable=False),
        sa.Column("financial_year", sa.String(24), nullable=False),
        sa.Column("data_origin", sa.String(24), nullable=False),
        sa.Column("scenario_type", sa.String(48), nullable=False),
        sa.Column("assumptions", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("result", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "source_forecast_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_runs.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_predictive_scenarios_owner_created", "predictive_scenarios", ["owner_id", "created_at"]
    )
    op.create_table(
        "performance_insights",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("subject_type", sa.String(24), nullable=False),
        sa.Column("subject_id", sa.String(240), nullable=False),
        sa.Column("facts", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("interpretation", sa.Text(), nullable=False),
        sa.Column("consideration", sa.Text(), nullable=False),
        sa.Column("financial_year", sa.String(24), nullable=False),
        sa.Column("data_origin", sa.String(24), nullable=False),
        sa.Column("reporting_period", sa.String(32), nullable=False),
        sa.Column(
            "source_forecast_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_record_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column(
            "generated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_performance_insights_scope_created",
        "performance_insights",
        ["financial_year", "data_origin", "created_at"],
    )
    permissions = {
        "predictive:read": "View forecast, risk and scenario results.",
        "predictive:run": "Generate forecasts and risk assessments.",
        "predictive:scenario": "Create and run hypothetical performance scenarios.",
        "predictive:insights": "Generate traceable performance insights.",
        "predictive:export": "Export predictive performance reports.",
    }
    grants = {
        "predictive:read": ("board", "executive", "analyst", "performance_officer"),
        "predictive:run": ("executive", "analyst", "performance_officer"),
        "predictive:scenario": ("executive", "analyst", "performance_officer"),
        "predictive:insights": ("executive", "analyst", "performance_officer"),
        "predictive:export": ("executive", "analyst", "performance_officer"),
    }
    for code, description in permissions.items():
        op.execute(
            sa.text(
                "INSERT INTO permissions(id, code, description) VALUES (gen_random_uuid(), :code, :description) ON CONFLICT (code) DO UPDATE SET description = EXCLUDED.description"
            ).bindparams(code=code, description=description)
        )
        for role in grants[code]:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions(role_id, permission_id) SELECT roles.id, permissions.id FROM roles CROSS JOIN permissions WHERE roles.code=:role AND permissions.code=:permission ON CONFLICT DO NOTHING"
                ).bindparams(role=role, permission=code)
            )


def downgrade() -> None:
    for code in (
        "predictive:read",
        "predictive:run",
        "predictive:scenario",
        "predictive:insights",
        "predictive:export",
    ):
        op.execute(
            sa.text(
                "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code=:code)"
            ).bindparams(code=code)
        )
        op.execute(sa.text("DELETE FROM permissions WHERE code=:code").bindparams(code=code))
    op.drop_index("ix_performance_insights_scope_created", table_name="performance_insights")
    op.drop_table("performance_insights")
    op.drop_index("ix_predictive_scenarios_owner_created", table_name="predictive_scenarios")
    op.drop_table("predictive_scenarios")
    op.drop_index("ix_predictive_risks_origin_created", table_name="performance_risk_alerts")
    op.drop_table("performance_risk_alerts")
    op.drop_index("ix_forecast_results_programme_status", table_name="forecast_results")
    op.drop_index("ix_forecast_results_run_indicator", table_name="forecast_results")
    op.drop_table("forecast_results")
    op.drop_index("ix_forecast_runs_scope_created", table_name="forecast_runs")
    op.drop_table("forecast_runs")
