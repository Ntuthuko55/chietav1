"""Persisted strategic intervention, action and decision governance records."""

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import JSONB_TYPE, Base


class StrategicManagementOption(Base):
    __tablename__ = "strategic_management_options"
    __table_args__ = (
        UniqueConstraint("category", "code", name="uq_strategic_option_category_code"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    category: Mapped[str] = mapped_column(String(48), index=True)
    code: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class ManagementIntervention(Base):
    __tablename__ = "management_interventions"
    __table_args__ = (
        Index("ix_management_interventions_programme_status", "programme", "status"),
        Index("ix_management_interventions_deadline", "target_completion_date", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    intervention_type: Mapped[str] = mapped_column(String(48))
    programme: Mapped[str] = mapped_column(String(240))
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    performance_issue: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    objective: Mapped[str] = mapped_column(Text)
    proposed_activities: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    responsible_manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    assigned_team: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    start_date: Mapped[date] = mapped_column(Date)
    target_completion_date: Mapped[date] = mapped_column(Date)
    priority: Mapped[str] = mapped_column(String(24))
    expected_outcome: Mapped[str] = mapped_column(Text)
    success_measurement: Mapped[str] = mapped_column(Text)
    forecast_result_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("forecast_results.id", ondelete="SET NULL")
    )
    risk_alert_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("performance_risk_alerts.id", ondelete="SET NULL")
    )
    related_decision_reference: Mapped[str | None] = mapped_column(String(48))
    performance_snapshot: Mapped[dict[str, object]] = mapped_column(JSONB_TYPE, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")
    status_history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class InterventionMilestone(Base):
    __tablename__ = "intervention_milestones"
    __table_args__ = (Index("ix_intervention_milestones_due", "due_date", "status"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    intervention_id: Mapped[UUID] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="NOT_STARTED")
    status_history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InterventionProgressUpdate(Base):
    __tablename__ = "intervention_progress_updates"
    __table_args__ = (
        Index("ix_intervention_updates_intervention", "intervention_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    intervention_id: Mapped[UUID] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="CASCADE")
    )
    progress: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text)
    challenge: Mapped[str | None] = mapped_column(Text)
    support_request: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CorrectiveAction(Base):
    __tablename__ = "corrective_actions"
    __table_args__ = (
        Index("ix_corrective_actions_status_due", "status", "due_date"),
        Index("ix_corrective_actions_assignee_status", "assigned_user_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    intervention_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="SET NULL")
    )
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    programme: Mapped[str] = mapped_column(String(240))
    assigned_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    responsible_manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    priority: Mapped[str] = mapped_column(String(24))
    start_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    expected_deliverable: Mapped[str] = mapped_column(Text)
    completion_criteria: Mapped[str] = mapped_column(Text)
    evidence_requirements: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    status: Mapped[str] = mapped_column(String(24), default="NOT_STARTED")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CorrectiveActionEvent(Base):
    __tablename__ = "corrective_action_events"
    __table_args__ = (Index("ix_corrective_action_events_action", "action_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    action_id: Mapped[UUID] = mapped_column(ForeignKey("corrective_actions.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str | None] = mapped_column(String(24))
    comment: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PerformanceImprovementPlan(Base):
    __tablename__ = "performance_improvement_plans"
    __table_args__ = (Index("ix_improvement_plans_programme_status", "programme", "status"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    programme: Mapped[str] = mapped_column(String(240))
    indicator_ids: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    baseline_performance: Mapped[str | None] = mapped_column(String(80))
    current_performance: Mapped[str | None] = mapped_column(String(80))
    approved_target: Mapped[str | None] = mapped_column(String(80))
    performance_gap: Mapped[str | None] = mapped_column(String(80))
    root_cause_assessment: Mapped[str] = mapped_column(Text)
    root_cause_source: Mapped[str] = mapped_column(String(24), default="USER_PROVIDED")
    improvement_objective: Mapped[str] = mapped_column(Text)
    activities: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    responsible_manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    supporting_team: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    expected_outcomes: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    success_criteria: Mapped[str] = mapped_column(Text)
    monitoring_schedule: Mapped[str] = mapped_column(Text, default="")
    evaluation_criteria: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")
    review_comments: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ImprovementPlanMilestone(Base):
    __tablename__ = "improvement_plan_milestones"
    __table_args__ = (Index("ix_improvement_plan_milestones_due", "due_date", "status"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_improvement_plans.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="NOT_STARTED")
    history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResponsibilityAssignment(Base):
    __tablename__ = "responsibility_assignments"
    __table_args__ = (Index("ix_responsibility_assignments_user", "assigned_user_id", "status"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[UUID] = mapped_column(Uuid)
    assigned_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    responsible_manager_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    supporting_team: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ManagementDecision(Base):
    __tablename__ = "management_decisions"
    __table_args__ = (Index("ix_management_decisions_status_date", "status", "decision_date"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(48))
    programme: Mapped[str | None] = mapped_column(String(240))
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    intervention_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="SET NULL")
    )
    meeting_reference: Mapped[str | None] = mapped_column(String(120))
    decision_date: Mapped[date] = mapped_column(Date)
    decision_owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    approving_authority_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    follow_up_actions: Mapped[list[str]] = mapped_column(JSONB_TYPE, default=list)
    review_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")
    implementation_status: Mapped[str] = mapped_column(String(24), default="NOT_STARTED")
    history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PerformanceEscalation(Base):
    __tablename__ = "performance_escalations"
    __table_args__ = (Index("ix_performance_escalations_status_due", "status", "resolution_date"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(48))
    programme: Mapped[str | None] = mapped_column(String(240))
    indicator_id: Mapped[str | None] = mapped_column(String(120))
    intervention_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="SET NULL")
    )
    risk_alert_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("performance_risk_alerts.id", ondelete="SET NULL")
    )
    risk_level: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str] = mapped_column(Text)
    management_level: Mapped[str] = mapped_column(String(80))
    responsible_manager_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    escalation_date: Mapped[date] = mapped_column(Date)
    resolution_date: Mapped[date] = mapped_column(Date)
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    status: Mapped[str] = mapped_column(String(24), default="OPEN")
    history: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class InterventionEffectivenessAssessment(Base):
    __tablename__ = "intervention_effectiveness_assessments"
    __table_args__ = (
        Index("ix_effectiveness_intervention_date", "intervention_id", "assessed_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    intervention_id: Mapped[UUID] = mapped_column(
        ForeignKey("management_interventions.id", ondelete="CASCADE")
    )
    baseline_value: Mapped[str | None] = mapped_column(String(80))
    before_value: Mapped[str | None] = mapped_column(String(80))
    during_value: Mapped[str | None] = mapped_column(String(80))
    after_value: Mapped[str | None] = mapped_column(String(80))
    target_value: Mapped[str | None] = mapped_column(String(80))
    unit: Mapped[str | None] = mapped_column(String(80))
    measurement_method: Mapped[str] = mapped_column(String(120))
    period_comparison: Mapped[str] = mapped_column(String(120))
    findings: Mapped[str] = mapped_column(Text)
    evidence_reviewed: Mapped[list[dict[str, object]]] = mapped_column(JSONB_TYPE, default=list)
    observed_change: Mapped[str | None] = mapped_column(String(80))
    remaining_gap: Mapped[str | None] = mapped_column(String(80))
    outcome: Mapped[str] = mapped_column(String(24))
    reviewer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
