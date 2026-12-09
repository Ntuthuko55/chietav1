"""Persisted governance metadata; operational status is reported only from real sources."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GovernanceDataSource(Base):
    __tablename__ = "governance_data_sources"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    source_type: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str] = mapped_column(String(160), default="")
    integration_method: Mapped[str] = mapped_column(String(32), default="manual_upload")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    secret_reference: Mapped[str | None] = mapped_column(String(240))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class GovernanceDictionaryEntry(Base):
    __tablename__ = "governance_dictionary_entries"
    __table_args__ = (
        Index("ix_governance_dictionary_dataset_field", "dataset_id", "field_name", unique=True),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    field_name: Mapped[str] = mapped_column(String(160))
    display_name: Mapped[str] = mapped_column(String(160))
    data_type: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="")
    business_definition: Mapped[str] = mapped_column(Text, default="")
    validation_rules: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sensitivity: Mapped[str] = mapped_column(
        String(24), default="UNCLASSIFIED", server_default="UNCLASSIFIED"
    )
    owner: Mapped[str] = mapped_column(String(160), default="")
    updated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class GovernanceDictionaryHistory(Base):
    __tablename__ = "governance_dictionary_history"
    __table_args__ = (Index("ix_governance_dictionary_history_entry", "entry_id", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    entry_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_dictionary_entries.id", ondelete="CASCADE")
    )
    action: Mapped[str] = mapped_column(String(24))
    snapshot: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    actor_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GovernanceQualityRule(Base):
    __tablename__ = "governance_quality_rules"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160))
    dimension: Mapped[str] = mapped_column(String(32))
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    field_name: Mapped[str | None] = mapped_column(String(160))
    rule_type: Mapped[str] = mapped_column(String(32))
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GovernanceQualityRun(Base):
    __tablename__ = "governance_quality_runs"
    __table_args__ = (Index("ix_governance_quality_runs_dataset", "dataset_id", "started_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    triggered_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(24))
    rules_evaluated: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    issues_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GovernanceQualityIssue(Base):
    __tablename__ = "governance_quality_issues"
    __table_args__ = (Index("ix_governance_quality_issues_status", "status", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_quality_runs.id", ondelete="CASCADE")
    )
    rule_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_quality_rules.id", ondelete="RESTRICT")
    )
    column_id: Mapped[UUID] = mapped_column(ForeignKey("dataset_columns.id", ondelete="RESTRICT"))
    issue_code: Mapped[str] = mapped_column(String(48))
    status: Mapped[str] = mapped_column(String(24), default="open", server_default="open")
    affected_records: Mapped[int | None] = mapped_column(Integer)
    assigned_to: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolution_comment: Mapped[str] = mapped_column(Text, default="")
    resolved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GovernanceIntegrationExecution(Base):
    __tablename__ = "governance_integration_executions"
    __table_args__ = (Index("ix_governance_integration_history", "source_id", "attempted_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_data_sources.id", ondelete="CASCADE")
    )
    operation: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24))
    message: Mapped[str] = mapped_column(Text, default="")
    actor_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GovernanceWorkerHeartbeat(Base):
    __tablename__ = "governance_worker_heartbeats"
    worker_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GovernanceJobDefinition(Base):
    __tablename__ = "governance_job_definitions"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    schedule_expression: Mapped[str | None] = mapped_column(String(120))
    handler_key: Mapped[str] = mapped_column(String(64))
    interval_seconds: Mapped[int | None] = mapped_column(Integer)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GovernanceJobRun(Base):
    __tablename__ = "governance_job_runs"
    __table_args__ = (Index("ix_governance_job_runs_job_created", "job_id", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_job_definitions.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(String(24))
    message: Mapped[str] = mapped_column(Text, default="")
    attempt: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"))
    result: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
