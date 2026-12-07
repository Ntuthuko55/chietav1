"""Persisted performance processing, evidence, findings and reconciliation history."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AppIngestionRun(Base):
    __tablename__ = "app_ingestion_runs"
    __table_args__ = (
        Index("ix_app_ingestion_runs_dataset_created", "dataset_id", "created_at"),
        Index("ix_app_ingestion_runs_version", "dataset_version_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    source_sha256: Mapped[str] = mapped_column(String(64))
    mapping_template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("mapping_templates.id", ondelete="SET NULL")
    )
    mapping_template_version: Mapped[int | None] = mapped_column(Integer)
    triggered_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    data_origin: Mapped[str] = mapped_column(String(24), default="UNCLASSIFIED")
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppPerformanceRecord(Base):
    __tablename__ = "app_performance_records"
    __table_args__ = (
        UniqueConstraint(
            "ingestion_run_id",
            "worksheet_index",
            "source_row_number",
            name="uq_app_performance_records_source_row",
        ),
        Index("ix_app_performance_records_run_indicator", "ingestion_run_id", "indicator_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    ingestion_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_ingestion_runs.id", ondelete="CASCADE")
    )
    source_dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    indicator_name: Mapped[str | None] = mapped_column(Text)
    programme: Mapped[str | None] = mapped_column(String(240))
    category: Mapped[str | None] = mapped_column(String(240))
    financial_year: Mapped[str | None] = mapped_column(String(24))
    reporting_period: Mapped[str | None] = mapped_column(String(32))
    unit_of_measure: Mapped[str | None] = mapped_column(String(120))
    calculation_method: Mapped[str | None] = mapped_column(String(64))
    annual_target: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    period_target: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    period_actual: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    cumulative_actual: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    baseline_value: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    reported_variance: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    calculated_variance: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    reported_achievement_percentage: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    calculated_achievement_percentage: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    reported_status: Mapped[str | None] = mapped_column(String(64))
    calculated_status: Mapped[str | None] = mapped_column(String(64))
    calculation_state: Mapped[str] = mapped_column(String(32))
    validation_status: Mapped[str] = mapped_column(String(32), default="pending")
    worksheet_name: Mapped[str] = mapped_column(String(180))
    worksheet_index: Mapped[int] = mapped_column(Integer)
    source_row_number: Mapped[int] = mapped_column(Integer)
    data_origin: Mapped[str] = mapped_column(String(24), default="UNCLASSIFIED")
    source_values: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class PerformanceRuleSet(Base):
    """Versioned four-robot rules; thresholds remain provisional until approved."""

    __tablename__ = "performance_rule_sets"
    __table_args__ = (UniqueConstraint("code", "version", name="uq_performance_rule_set_version"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), default="CHIETA-FOUR-ROBOT")
    name: Mapped[str] = mapped_column(String(180))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    provisional: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    effective_financial_year: Mapped[str | None] = mapped_column(String(24))
    effective_reporting_period: Mapped[str | None] = mapped_column(String(32))
    change_rationale: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PerformanceClassificationRule(Base):
    __tablename__ = "performance_classification_rules"
    __table_args__ = (
        UniqueConstraint("rule_set_id", "robot_id", name="uq_performance_rule_robot"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    rule_set_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_rule_sets.id", ondelete="CASCADE")
    )
    robot_id: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    colour: Mapped[str] = mapped_column(String(16))
    minimum: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    maximum: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    direction: Mapped[str] = mapped_column(String(32), default="higher_is_better")
    methodology: Mapped[str | None] = mapped_column(String(64))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class PerformanceClassificationHistory(Base):
    __tablename__ = "performance_classification_history"
    __table_args__ = (
        Index(
            "ix_perf_classification_context", "indicator_id", "financial_year", "reporting_period"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    performance_record_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_performance_records.id", ondelete="RESTRICT")
    )
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    rule_set_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_rule_sets.id", ondelete="RESTRICT")
    )
    rule_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("performance_classification_rules.id", ondelete="SET NULL")
    )
    indicator_id: Mapped[str] = mapped_column(String(120))
    financial_year: Mapped[str | None] = mapped_column(String(24))
    reporting_period: Mapped[str | None] = mapped_column(String(32))
    calculated_value: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    classification: Mapped[str] = mapped_column(String(32))
    explanation: Mapped[str] = mapped_column(Text)
    calculation_method: Mapped[str | None] = mapped_column(String(64))
    classified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AppSourceEvidence(Base):
    __tablename__ = "app_source_evidence"
    __table_args__ = (
        Index("ix_app_source_evidence_record", "performance_record_id"),
        Index("ix_app_source_evidence_version", "dataset_version_id", "worksheet_name"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    ingestion_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_ingestion_runs.id", ondelete="CASCADE")
    )
    performance_record_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_performance_records.id", ondelete="CASCADE")
    )
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    file_checksum: Mapped[str] = mapped_column(String(64))
    worksheet_name: Mapped[str] = mapped_column(String(180))
    worksheet_index: Mapped[int] = mapped_column(Integer)
    field_name: Mapped[str | None] = mapped_column(String(120))
    cell_address: Mapped[str] = mapped_column(String(32))
    row_number: Mapped[int] = mapped_column(Integer)
    column_number: Mapped[int] = mapped_column(Integer)
    original_value: Mapped[object | None] = mapped_column(JSON)
    original_formula: Mapped[str | None] = mapped_column(Text)
    parsed_value: Mapped[object | None] = mapped_column(JSON)
    transformation_method: Mapped[str] = mapped_column(String(180))
    mapping_template_version: Mapped[int | None] = mapped_column(Integer)
    formula_state: Mapped[str | None] = mapped_column(String(40))
    data_origin: Mapped[str] = mapped_column(String(24), default="UNCLASSIFIED")


class AppValidationRuleSet(Base):
    __tablename__ = "validation_rule_sets"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_validation_rule_sets_code_version"),
        Index("ix_validation_rule_sets_code_status", "code", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(180))
    version: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    applicable_dataset_type: Mapped[str] = mapped_column(String(64), default="APP_QPR")
    status: Mapped[str] = mapped_column(String(24), default="active")
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppValidationRule(Base):
    __tablename__ = "validation_rules"
    __table_args__ = (
        UniqueConstraint("rule_set_id", "rule_id", name="uq_validation_rules_set_rule"),
        Index("ix_validation_rules_set_enabled", "rule_set_id", "enabled"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    rule_set_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_rule_sets.id", ondelete="CASCADE")
    )
    rule_id: Mapped[str] = mapped_column(String(48))
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    dimension: Mapped[str] = mapped_column(String(32))
    severity: Mapped[str] = mapped_column(String(16))
    scope: Mapped[str] = mapped_column(String(24))
    applicable_fields: Mapped[list[str]] = mapped_column(JSON, default=list)
    evaluator_type: Mapped[str] = mapped_column(String(48))
    parameters: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    tolerance: Mapped[str] = mapped_column(String(64), default="0")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    publication_blocking: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    version: Mapped[int] = mapped_column(Integer, default=1)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AppValidationRun(Base):
    __tablename__ = "validation_runs"
    __table_args__ = (
        Index("ix_validation_runs_dataset_created", "dataset_id", "created_at"),
        Index("ix_validation_runs_ingestion", "ingestion_run_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    ingestion_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_ingestion_runs.id", ondelete="CASCADE")
    )
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    narrative_dataset_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL")
    )
    reference_dataset_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL")
    )
    rule_set_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("validation_rule_sets.id", ondelete="SET NULL")
    )
    triggered_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    rule_set_name: Mapped[str] = mapped_column(String(120), default="APP-QPR")
    rule_set_version: Mapped[int] = mapped_column(Integer, default=1)
    rules_snapshot: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    context_snapshot: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="completed")
    content_fingerprint: Mapped[str] = mapped_column(String(64))
    summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)


class AppValidationFinding(Base):
    __tablename__ = "validation_findings"
    __table_args__ = (
        UniqueConstraint(
            "validation_run_id", "fingerprint", name="uq_validation_findings_fingerprint"
        ),
        Index("ix_validation_findings_run_status", "validation_run_id", "status"),
        CheckConstraint("severity IN ('INFO', 'WARNING', 'CRITICAL')", name="severity"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    validation_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_runs.id", ondelete="CASCADE")
    )
    rule_id: Mapped[str] = mapped_column(String(48))
    discrepancy_id: Mapped[str] = mapped_column(String(48))
    severity: Mapped[str] = mapped_column(String(16))
    dimension: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(Text)
    programme: Mapped[str | None] = mapped_column(String(240))
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    recommended_action: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    assigned_to: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    publication_blocking: Mapped[bool] = mapped_column(default=False)
    accepted_exception_id: Mapped[UUID | None] = mapped_column(Uuid)
    data_origin: Mapped[str] = mapped_column(String(24), default="UNCLASSIFIED")
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    fingerprint: Mapped[str] = mapped_column(String(64))


class AppFindingEvidence(Base):
    __tablename__ = "validation_finding_evidence"
    __table_args__ = (Index("ix_validation_finding_evidence_finding", "finding_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_findings.id", ondelete="CASCADE")
    )
    source_evidence_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_source_evidence.id", ondelete="SET NULL")
    )
    evidence: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class AppValidationRuleResult(Base):
    __tablename__ = "validation_rule_results"
    __table_args__ = (
        UniqueConstraint(
            "validation_run_id", "rule_id", name="uq_validation_rule_results_run_rule"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    validation_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_runs.id", ondelete="CASCADE")
    )
    rule_id: Mapped[str] = mapped_column(String(48))
    status: Mapped[str] = mapped_column(String(24))
    finding_count: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class AppFindingComment(Base):
    __tablename__ = "validation_finding_comments"
    __table_args__ = (Index("ix_validation_finding_comments_finding", "finding_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_findings.id", ondelete="CASCADE")
    )
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppFindingHistory(Base):
    __tablename__ = "validation_finding_history"
    __table_args__ = (Index("ix_validation_finding_history_finding", "finding_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_findings.id", ondelete="CASCADE")
    )
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(48))
    previous_state: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    new_state: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppValidationException(Base):
    __tablename__ = "validation_exceptions"
    __table_args__ = (
        Index("ix_validation_exceptions_finding_status", "finding_id", "status"),
        CheckConstraint("status IN ('pending', 'accepted', 'rejected')", name="status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_findings.id", ondelete="CASCADE")
    )
    requested_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    rationale: Mapped[str] = mapped_column(Text)
    decision_rationale: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppReconciliationMeasure(Base):
    __tablename__ = "reconciliation_measures"
    __table_args__ = (Index("ix_reconciliation_measures_run", "validation_run_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    validation_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation_runs.id", ondelete="CASCADE")
    )
    measure: Mapped[str] = mapped_column(String(120))
    programme: Mapped[str | None] = mapped_column(String(240))
    source_a: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    source_b: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    source_c: Mapped[str | None] = mapped_column(Text)
    difference: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    unit: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(32))
    source_evidence: Mapped[dict[str, object] | None] = mapped_column(JSON)
    data_origin: Mapped[str] = mapped_column(String(24), default="UNCLASSIFIED")


class AppReconciliationComment(Base):
    __tablename__ = "reconciliation_comments"
    __table_args__ = (Index("ix_reconciliation_comments_measure", "measure_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    measure_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_measures.id", ondelete="CASCADE")
    )
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AppReconciliationDecision(Base):
    __tablename__ = "reconciliation_decisions"
    __table_args__ = (
        Index("ix_reconciliation_decisions_measure", "measure_id", "created_at"),
        CheckConstraint(
            "decision IN ('accept_source_a', 'accept_source_b', 'request_correction', "
            "'owner_to_confirm', 'keep_both', 'defer')",
            name="decision",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    measure_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_measures.id", ondelete="CASCADE")
    )
    decided_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decision: Mapped[str] = mapped_column(String(32))
    rationale: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
