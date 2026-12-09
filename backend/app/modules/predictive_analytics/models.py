"""Versioned forecasts, risk assessments, reproducible scenarios and insights."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import JSONB_TYPE, Base


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (
        Index("ix_forecast_runs_scope_created", "financial_year", "data_origin", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    financial_year: Mapped[str] = mapped_column(String(24))
    reporting_period: Mapped[str] = mapped_column(String(32))
    data_origin: Mapped[str] = mapped_column(String(24))
    source_dataset_version_ids: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    input_snapshot: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    method_version: Mapped[str] = mapped_column(String(40), default="chieta-forecast-v1")
    triggered_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastResult(Base):
    __tablename__ = "forecast_results"
    __table_args__ = (
        Index("ix_forecast_results_run_indicator", "forecast_run_id", "indicator_id"),
        Index("ix_forecast_results_programme_status", "programme", "forecast_status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    forecast_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("forecast_runs.id", ondelete="CASCADE")
    )
    indicator_id: Mapped[str] = mapped_column(String(120))
    indicator_name: Mapped[str | None] = mapped_column(Text)
    programme: Mapped[str | None] = mapped_column(String(240))
    category: Mapped[str | None] = mapped_column(String(240))
    unit_of_measure: Mapped[str | None] = mapped_column(String(120))
    calculation_method: Mapped[str | None] = mapped_column(String(64))
    annual_target: Mapped[str | None] = mapped_column(String(80))
    current_actual: Mapped[str | None] = mapped_column(String(80))
    forecast_value: Mapped[str | None] = mapped_column(String(80))
    achievement_percentage: Mapped[str | None] = mapped_column(String(80))
    shortfall_or_surplus: Mapped[str | None] = mapped_column(String(80))
    forecast_status: Mapped[str] = mapped_column(String(32))
    method: Mapped[str] = mapped_column(String(48))
    method_reason: Mapped[str] = mapped_column(Text)
    sufficiency: Mapped[str] = mapped_column(String(32))
    data_completeness: Mapped[str] = mapped_column(String(80))
    data_quality_status: Mapped[str] = mapped_column(String(32), default="valid")
    periods_remaining: Mapped[int] = mapped_column(Integer, default=0)
    historical_points: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    forecast_points: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    evidence_record_ids: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    evaluation: Mapped[dict[str, object]] = mapped_column(JSONB_TYPE, default=dict)


class PerformanceRiskAlert(Base):
    __tablename__ = "performance_risk_alerts"
    __table_args__ = (Index("ix_predictive_risks_origin_created", "data_origin", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    forecast_result_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("forecast_results.id", ondelete="SET NULL")
    )
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    programme: Mapped[str | None] = mapped_column(String(240))
    risk_type: Mapped[str] = mapped_column(String(32))
    risk_level: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    data_origin: Mapped[str] = mapped_column(String(24))
    financial_year: Mapped[str] = mapped_column(String(24))
    identified_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PredictiveScenario(Base):
    __tablename__ = "predictive_scenarios"
    __table_args__ = (Index("ix_predictive_scenarios_owner_created", "owner_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(180))
    target_type: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[str] = mapped_column(String(240))
    financial_year: Mapped[str] = mapped_column(String(24))
    data_origin: Mapped[str] = mapped_column(String(24))
    scenario_type: Mapped[str] = mapped_column(String(48))
    assumptions: Mapped[dict[str, object]] = mapped_column(JSONB_TYPE, default=dict)
    result: Mapped[dict[str, object]] = mapped_column(JSONB_TYPE, default=dict)
    source_forecast_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("forecast_runs.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PerformanceInsight(Base):
    __tablename__ = "performance_insights"
    __table_args__ = (
        Index(
            "ix_performance_insights_scope_created", "financial_year", "data_origin", "created_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(180))
    summary: Mapped[str] = mapped_column(Text)
    subject_type: Mapped[str] = mapped_column(String(24))
    subject_id: Mapped[str] = mapped_column(String(240))
    facts: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    interpretation: Mapped[str] = mapped_column(Text)
    consideration: Mapped[str] = mapped_column(Text)
    financial_year: Mapped[str] = mapped_column(String(24))
    data_origin: Mapped[str] = mapped_column(String(24))
    reporting_period: Mapped[str] = mapped_column(String(32))
    source_forecast_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("forecast_runs.id", ondelete="CASCADE")
    )
    source_record_ids: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    generated_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
