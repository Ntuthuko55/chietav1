"""Validated request shapes for strategic management workflows."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConfiguredOptionInput(InputModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z][A-Z0-9_]*$")
    label: str = Field(min_length=2, max_length=120)


class ConfiguredOptionsUpdate(InputModel):
    options: list[ConfiguredOptionInput] = Field(min_length=1, max_length=50)

    @field_validator("options")
    @classmethod
    def unique_option_codes(cls, options: list[ConfiguredOptionInput]):
        codes = [option.code for option in options]
        if len(codes) != len(set(codes)):
            raise ValueError("Option codes must be unique within a category.")
        return options


class InterventionCreate(InputModel):
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=8000)
    intervention_type: str = Field(min_length=2, max_length=48)
    programme: str = Field(min_length=2, max_length=240)
    indicator_id: str | None = Field(default=None, max_length=120)
    performance_issue: str = Field(min_length=3, max_length=4000)
    rationale: str = Field(min_length=3, max_length=4000)
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)
    objective: str = Field(min_length=3, max_length=4000)
    proposed_activities: list[str] = Field(default_factory=list, max_length=50)
    responsible_manager_id: UUID
    assigned_team: list[str] = Field(default_factory=list, max_length=30)
    start_date: date
    target_completion_date: date
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    expected_outcome: str = Field(min_length=2, max_length=4000)
    success_measurement: str = Field(min_length=2, max_length=2000)
    forecast_result_id: UUID | None = None
    risk_alert_id: UUID | None = None
    related_decision_reference: str | None = Field(default=None, max_length=48)


class InterventionUpdate(InputModel):
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=3, max_length=8000)
    intervention_type: str | None = None
    programme: str | None = Field(default=None, max_length=240)
    indicator_id: str | None = Field(default=None, max_length=120)
    performance_issue: str | None = Field(default=None, max_length=4000)
    rationale: str | None = Field(default=None, max_length=4000)
    objective: str | None = Field(default=None, max_length=4000)
    proposed_activities: list[str] | None = Field(default=None, max_length=50)
    responsible_manager_id: UUID | None = None
    assigned_team: list[str] | None = Field(default=None, max_length=30)
    start_date: date | None = None
    target_completion_date: date | None = None
    priority: str | None = None
    expected_outcome: str | None = Field(default=None, max_length=4000)
    success_measurement: str | None = Field(default=None, max_length=2000)
    related_decision_reference: str | None = Field(default=None, max_length=48)


class TransitionInput(InputModel):
    reason: str = Field(min_length=3, max_length=2000)


class LifecycleInput(InputModel):
    target_status: str = Field(min_length=3, max_length=24)
    reason: str = Field(min_length=3, max_length=2000)


class ProgressInput(InputModel):
    progress: int = Field(ge=0, le=100)
    comment: str = Field(min_length=3, max_length=4000)
    challenge: str | None = Field(default=None, max_length=2000)
    support_request: str | None = Field(default=None, max_length=2000)
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)


class MilestoneInput(InputModel):
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=2000)
    due_date: date


class MilestoneUpdate(InputModel):
    status: Literal["NOT_STARTED", "IN_PROGRESS", "COMPLETED"]
    reason: str = Field(min_length=3, max_length=1000)


class ActionCreate(InputModel):
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=4000)
    intervention_id: UUID | None = None
    indicator_id: str | None = Field(default=None, max_length=120)
    programme: str = Field(min_length=2, max_length=240)
    assigned_user_id: UUID
    responsible_manager_id: UUID
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    start_date: date
    due_date: date
    expected_deliverable: str = Field(min_length=2, max_length=2000)
    completion_criteria: str = Field(min_length=2, max_length=2000)
    evidence_requirements: list[str] = Field(default_factory=list, max_length=30)


class ActionUpdate(InputModel):
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=3, max_length=4000)
    assigned_user_id: UUID | None = None
    responsible_manager_id: UUID | None = None
    priority: str | None = None
    start_date: date | None = None
    due_date: date | None = None
    expected_deliverable: str | None = Field(default=None, max_length=2000)
    completion_criteria: str | None = Field(default=None, max_length=2000)
    evidence_requirements: list[str] | None = Field(default=None, max_length=30)
    progress: int | None = Field(default=None, ge=0, le=100)
    status: Literal["NOT_STARTED", "IN_PROGRESS", "BLOCKED", "CANCELLED"] | None = None


class ActionReview(InputModel):
    decision: Literal["VERIFIED", "REJECTED", "MORE_EVIDENCE"]
    comment: str = Field(min_length=3, max_length=3000)
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)


class ImprovementPlanCreate(InputModel):
    title: str = Field(min_length=3, max_length=180)
    programme: str = Field(min_length=2, max_length=240)
    indicator_ids: list[str] = Field(min_length=1, max_length=50)
    baseline_performance: str | None = Field(default=None, max_length=80)
    current_performance: str | None = Field(default=None, max_length=80)
    approved_target: str | None = Field(default=None, max_length=80)
    performance_gap: str | None = Field(default=None, max_length=80)
    root_cause_assessment: str = Field(min_length=3, max_length=4000)
    improvement_objective: str = Field(min_length=3, max_length=4000)
    activities: list[dict[str, object]] = Field(default_factory=list, max_length=50)
    responsible_manager_id: UUID
    supporting_team: list[str] = Field(default_factory=list, max_length=30)
    start_date: date
    end_date: date
    expected_outcomes: list[str] = Field(default_factory=list, max_length=30)
    success_criteria: str = Field(min_length=3, max_length=2000)
    monitoring_schedule: str = Field(default="", max_length=1000)
    evaluation_criteria: str = Field(default="", max_length=2000)
    root_cause_source: Literal["USER_PROVIDED", "REVIEWED"] = "USER_PROVIDED"


class PlanUpdate(InputModel):
    title: str | None = Field(default=None, min_length=3, max_length=180)
    status: (
        Literal[
            "DRAFT", "SUBMITTED", "UNDER_REVIEW", "APPROVED", "REJECTED", "IN_PROGRESS", "COMPLETED"
        ]
        | None
    ) = None
    review_comment: str | None = Field(default=None, max_length=3000)
    activities: list[dict[str, object]] | None = Field(default=None, max_length=50)


class PlanMilestoneCreate(InputModel):
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=2000)
    due_date: date


class PlanMilestoneUpdate(InputModel):
    status: Literal["NOT_STARTED", "IN_PROGRESS", "COMPLETED"]
    reason: str = Field(min_length=3, max_length=1000)


class AssignmentCreate(InputModel):
    target_type: Literal["INTERVENTION", "ACTION", "IMPROVEMENT_PLAN", "ESCALATION"]
    target_id: UUID
    assigned_user_id: UUID
    responsible_manager_id: UUID | None = None
    supporting_team: list[str] = Field(default_factory=list, max_length=30)
    due_date: date | None = None
    reason: str = Field(min_length=3, max_length=1000)


class AssignmentUpdate(InputModel):
    assigned_user_id: UUID | None = None
    responsible_manager_id: UUID | None = None
    supporting_team: list[str] | None = Field(default=None, max_length=30)
    due_date: date | None = None
    status: Literal["ACTIVE", "COMPLETED", "CANCELLED"] | None = None
    reason: str = Field(min_length=3, max_length=1000)


class DecisionCreate(InputModel):
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=4000)
    category: str = Field(min_length=2, max_length=48)
    programme: str | None = Field(default=None, max_length=240)
    indicator_id: str | None = Field(default=None, max_length=120)
    intervention_id: UUID | None = None
    meeting_reference: str | None = Field(default=None, max_length=120)
    decision_date: date
    decision_owner_id: UUID
    approving_authority_id: UUID | None = None
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)
    follow_up_actions: list[str] = Field(default_factory=list, max_length=50)
    review_date: date | None = None


class EscalationCreate(InputModel):
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=4000)
    source: Literal[
        "PREDICTIVE_RISK",
        "PERFORMANCE_VARIANCE",
        "OVERDUE_ACTION",
        "FAILED_MILESTONE",
        "SUSTAINED_UNDERPERFORMANCE",
        "MANAGEMENT_DECISION",
        "MANUAL",
    ]
    programme: str | None = Field(default=None, max_length=240)
    indicator_id: str | None = Field(default=None, max_length=120)
    intervention_id: UUID | None = None
    risk_alert_id: UUID | None = None
    risk_level: Literal["LOW", "MODERATE", "HIGH", "CRITICAL", "INSUFFICIENT_INFORMATION"]
    reason: str = Field(min_length=3, max_length=3000)
    management_level: str = Field(min_length=2, max_length=80)
    responsible_manager_id: UUID
    escalation_date: date
    resolution_date: date
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)


class EscalationUpdate(InputModel):
    status: Literal["ACKNOWLEDGED", "UNDER_REVIEW", "ACTION_REQUIRED", "RESOLVED", "CLOSED"]
    reason: str = Field(min_length=3, max_length=2000)
    comment: str = Field(default="", max_length=3000)
    evidence: list[dict[str, object]] = Field(default_factory=list, max_length=30)


class EffectivenessCreate(InputModel):
    intervention_id: UUID
    baseline_value: str | None = Field(default=None, max_length=80)
    before_value: str | None = Field(default=None, max_length=80)
    during_value: str | None = Field(default=None, max_length=80)
    after_value: str | None = Field(default=None, max_length=80)
    target_value: str | None = Field(default=None, max_length=80)
    unit: str | None = Field(default=None, max_length=80)
    measurement_method: str = Field(min_length=2, max_length=120)
    period_comparison: str = Field(min_length=2, max_length=120)
    findings: str = Field(min_length=3, max_length=4000)
    evidence_reviewed: list[dict[str, object]] = Field(default_factory=list, max_length=30)
    remaining_gap: str | None = Field(default=None, max_length=80)
    outcome: str = Field(min_length=2, max_length=24)
