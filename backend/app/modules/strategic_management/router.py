"""Audited management intervention and decision-governance APIs."""

from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import User
from app.modules.performance.intelligence_api import _rows
from app.modules.predictive_analytics.models import (
    ForecastResult,
    ForecastRun,
    PerformanceRiskAlert,
)
from app.modules.strategic_management.models import (
    CorrectiveAction,
    CorrectiveActionEvent,
    ImprovementPlanMilestone,
    InterventionEffectivenessAssessment,
    InterventionMilestone,
    InterventionProgressUpdate,
    ManagementDecision,
    ManagementIntervention,
    PerformanceEscalation,
    PerformanceImprovementPlan,
    ResponsibilityAssignment,
    StrategicManagementOption,
)
from app.modules.strategic_management.schemas import (
    ActionCreate,
    ActionReview,
    ActionUpdate,
    AssignmentCreate,
    AssignmentUpdate,
    ConfiguredOptionsUpdate,
    DecisionCreate,
    EffectivenessCreate,
    EscalationCreate,
    EscalationUpdate,
    ImprovementPlanCreate,
    InterventionCreate,
    InterventionUpdate,
    LifecycleInput,
    MilestoneInput,
    MilestoneUpdate,
    PlanMilestoneCreate,
    PlanMilestoneUpdate,
    PlanUpdate,
    ProgressInput,
    TransitionInput,
)
from app.services.audit import record_event

router = APIRouter(prefix="/strategic-management", tags=["Strategic Management"])

ACTIVE_INTERVENTIONS = {"APPROVED", "IN_PROGRESS", "ON_HOLD"}
INTERVENTION_TRANSITIONS = {
    "DRAFT": {"SUBMITTED"},
    "SUBMITTED": {"UNDER_REVIEW", "APPROVED", "REJECTED"},
    "UNDER_REVIEW": {"APPROVED", "REJECTED"},
    "APPROVED": {"IN_PROGRESS", "ON_HOLD"},
    "IN_PROGRESS": {"ON_HOLD", "COMPLETED"},
    "ON_HOLD": {"IN_PROGRESS", "COMPLETED"},
    "COMPLETED": {"VERIFIED"},
    "VERIFIED": {"CLOSED"},
    "REJECTED": set(),
    "CLOSED": set(),
}
ACTION_STATES = {
    "NOT_STARTED",
    "IN_PROGRESS",
    "BLOCKED",
    "PENDING_REVIEW",
    "COMPLETED",
    "VERIFIED",
    "OVERDUE",
    "CANCELLED",
}
PROGRAMMES = (
    "Administration",
    "Research and Skills Planning",
    "Occupationally Directed Programmes",
    "Education and Training Quality Assurance",
)
CONFIGURABLE_OPTIONS = {
    "intervention-types": "INTERVENTION_TYPE",
    "decision-categories": "DECISION_CATEGORY",
    "effectiveness-outcomes": "EFFECTIVENESS_OUTCOME",
}


def _configured_options(db: Session, category: str) -> list[StrategicManagementOption]:
    return db.scalars(
        select(StrategicManagementOption)
        .where(
            StrategicManagementOption.category == category,
            StrategicManagementOption.enabled.is_(True),
        )
        .order_by(StrategicManagementOption.sort_order, StrategicManagementOption.code)
    ).all()


def _validate_configured_option(db: Session, category: str, code: str) -> None:
    exists = db.scalar(
        select(StrategicManagementOption.id).where(
            StrategicManagementOption.category == category,
            StrategicManagementOption.code == code,
            StrategicManagementOption.enabled.is_(True),
        )
    )
    if not exists:
        raise _fail(422, "OPTION_NOT_CONFIGURED", "Select an active configured management option.")


def _require(actor: Actor, permission: str) -> None:
    if permission not in actor.permissions:
        raise HTTPException(
            403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this management function.",
            },
        )


def _actor_id(actor: Actor) -> UUID:
    return actor.user.id


def _fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def _record(row, db: Session | None = None) -> dict[str, object]:
    result: dict[str, object] = {}
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        if isinstance(value, (UUID, date, datetime)):
            value = value.isoformat() if not isinstance(value, UUID) else str(value)
        result[column.name] = value
    if db is not None:
        for key in (
            "assigned_user_id",
            "responsible_manager_id",
            "decision_owner_id",
            "reviewer_id",
            "created_by",
        ):
            value = getattr(row, key, None)
            if value:
                user = db.get(User, value)
                result[key.removesuffix("_id") + "_name"] = (
                    user.display_name if user else "Unavailable"
                )
    if (
        isinstance(row, CorrectiveAction)
        and row.status in {"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}
        and row.due_date < date.today()
    ):
        result["status"] = "OVERDUE"
    return result


def _next_reference(prefix: str) -> str:
    return f"{prefix}-{datetime.now().strftime('%Y%m')}-{uuid4().hex[:8].upper()}"


def _audit(
    db: Session,
    request: Request,
    actor: Actor,
    event: str,
    target_id: UUID,
    details: dict[str, object] | None = None,
) -> None:
    record_event(
        db,
        request,
        event,
        "success",
        actor_user_id=_actor_id(actor),
        details={"record_id": str(target_id), **(details or {})},
    )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def _filtered_list(
    db: Session,
    model,
    *,
    page: int,
    page_size: int,
    search: str | None,
    programme: str | None,
    status: str | None,
    priority: str | None = None,
    assignee: UUID | None = None,
    due_before: date | None = None,
    exact_filters: dict[str, object] | None = None,
):
    stmt = select(model)
    if programme and hasattr(model, "programme"):
        stmt = stmt.where(model.programme.ilike(f"%{programme}%"))
    if status and hasattr(model, "status"):
        if model is CorrectiveAction and status == "OVERDUE":
            stmt = stmt.where(
                model.status.in_({"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}),
                model.due_date < date.today(),
            )
        else:
            stmt = stmt.where(model.status == status)
    if priority and hasattr(model, "priority"):
        stmt = stmt.where(model.priority == priority)
    if assignee and hasattr(model, "assigned_user_id"):
        stmt = stmt.where(model.assigned_user_id == assignee)
    for field, value in (exact_filters or {}).items():
        if value is not None and hasattr(model, field):
            stmt = stmt.where(getattr(model, field) == value)
    if due_before:
        field = (
            "due_date"
            if hasattr(model, "due_date")
            else "target_completion_date"
            if hasattr(model, "target_completion_date")
            else "resolution_date"
        )
        if hasattr(model, field):
            stmt = stmt.where(getattr(model, field) <= due_before)
    if search:
        text_columns = [
            getattr(model, col)
            for col in ("reference", "title", "description", "indicator_id")
            if hasattr(model, col)
        ]
        if text_columns:
            stmt = stmt.where(or_(*(col.ilike(f"%{search}%") for col in text_columns)))
    count = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order_field = "updated_at" if hasattr(model, "updated_at") else "created_at"
    rows = db.scalars(
        stmt.order_by(getattr(model, order_field).desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [_record(row, db) for row in rows],
        "total": count,
        "page": page,
        "page_size": page_size,
    }


def _transition(row, target: str, reason: str, actor: Actor, field: str = "status") -> None:
    current = getattr(row, field)
    allowed = (
        INTERVENTION_TRANSITIONS.get(current, set())
        if isinstance(row, ManagementIntervention)
        else set()
    )
    if target not in allowed:
        raise _fail(
            409, "INVALID_TRANSITION", f"Cannot move this record from {current} to {target}."
        )
    row.status_history = [
        *row.status_history,
        {
            "from": current,
            "to": target,
            "reason": reason,
            "user_id": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    setattr(row, field, target)


def _user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if not user or user.status != "active":
        raise _fail(422, "USER_UNAVAILABLE", "Choose an active user for this responsibility.")
    return user


def _intervention(db: Session, item_id: UUID) -> ManagementIntervention:
    row = db.get(ManagementIntervention, item_id)
    if not row:
        raise _fail(404, "INTERVENTION_NOT_FOUND", "Intervention not found.")
    return row


def _action(db: Session, item_id: UUID) -> CorrectiveAction:
    row = db.get(CorrectiveAction, item_id)
    if not row:
        raise _fail(404, "ACTION_NOT_FOUND", "Corrective action not found.")
    return row


def _forecast_visible(db: Session, actor: Actor, result: ForecastResult) -> bool:
    run = db.get(ForecastRun, result.forecast_run_id)
    if not run or not ({"performance:read", "app.records.read"} & actor.permissions):
        return False
    permitted_ids = {
        str(row.id) for row in _rows(actor, db, data_origin=run.data_origin, deduplicate=False)
    }
    return bool(result.evidence_record_ids) and set(result.evidence_record_ids).issubset(
        permitted_ids
    )


def _validate_source(db: Session, actor: Actor, payload: InterventionCreate) -> dict[str, object]:
    alert = None
    if payload.risk_alert_id:
        alert = db.get(PerformanceRiskAlert, payload.risk_alert_id)
        if not alert:
            raise _fail(422, "RISK_NOT_FOUND", "The linked Phase 8 risk alert does not exist.")
        linked_result = (
            db.get(ForecastResult, alert.forecast_result_id) if alert.forecast_result_id else None
        )
        if not linked_result or not _forecast_visible(db, actor, linked_result):
            raise _fail(
                404,
                "RISK_NOT_FOUND",
                "The linked Phase 8 risk alert is outside your authorised data scope.",
            )
        if payload.indicator_id and alert.indicator_id != payload.indicator_id:
            raise _fail(
                422, "SOURCE_MISMATCH", "The risk alert does not match the selected indicator."
            )
        if payload.forecast_result_id and alert.forecast_result_id != payload.forecast_result_id:
            raise _fail(
                422, "SOURCE_MISMATCH", "The risk alert and forecast result are not linked."
            )
    result = (
        db.get(ForecastResult, payload.forecast_result_id) if payload.forecast_result_id else None
    )
    if payload.forecast_result_id and not result:
        raise _fail(422, "FORECAST_NOT_FOUND", "The linked Phase 8 forecast result does not exist.")
    if result and not _forecast_visible(db, actor, result):
        raise _fail(
            404,
            "FORECAST_NOT_FOUND",
            "The linked Phase 8 forecast is outside your authorised data scope.",
        )
    if result and payload.indicator_id and result.indicator_id != payload.indicator_id:
        raise _fail(422, "SOURCE_MISMATCH", "The forecast does not match the selected indicator.")
    if result and payload.programme.casefold() not in (result.programme or "").casefold():
        raise _fail(422, "SOURCE_MISMATCH", "The forecast does not match the selected programme.")
    if result:
        run = db.get(ForecastRun, result.forecast_run_id)
        snapshot = {
            "indicator_id": result.indicator_id,
            "indicator_name": result.indicator_name,
            "programme": result.programme,
            "annual_target": result.annual_target,
            "current_actual": result.current_actual,
            "forecast_value": result.forecast_value,
            "forecast_status": result.forecast_status,
            "method": result.method,
            "data_completeness": result.data_completeness,
            "financial_year": run.financial_year if run else None,
            "reporting_period": run.reporting_period if run else None,
            "data_origin": run.data_origin if run else None,
            "source_record_ids": result.evidence_record_ids,
        }
    else:
        snapshot = {}
    if alert:
        snapshot["risk"] = {
            "alert_id": str(alert.id),
            "risk_type": alert.risk_type,
            "risk_level": alert.risk_level,
            "reason": alert.reason,
            "evidence": alert.evidence,
            "financial_year": alert.financial_year,
            "data_origin": alert.data_origin,
        }
    return snapshot


@router.get("/options")
def management_options(actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    active_users = db.scalars(
        select(User).where(User.status == "active").order_by(User.display_name)
    ).all()
    configured: dict[str, list[dict[str, str]]] = {}
    for option in db.scalars(
        select(StrategicManagementOption)
        .where(StrategicManagementOption.enabled.is_(True))
        .order_by(StrategicManagementOption.category, StrategicManagementOption.sort_order)
    ).all():
        configured.setdefault(option.category, []).append(
            {"value": option.code, "label": option.label}
        )
    return {
        "programmes": list(PROGRAMMES),
        "intervention_types": [
            option["value"] for option in configured.get("INTERVENTION_TYPE", [])
        ],
        "intervention_type_options": configured.get("INTERVENTION_TYPE", []),
        "decision_category_options": configured.get("DECISION_CATEGORY", []),
        "effectiveness_outcome_options": configured.get("EFFECTIVENESS_OUTCOME", []),
        "priorities": ["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        "users": [{"id": str(user.id), "display_name": user.display_name} for user in active_users],
        "statuses": {
            "interventions": sorted(INTERVENTION_TRANSITIONS),
            "actions": sorted(ACTION_STATES),
            "plans": [
                "DRAFT",
                "SUBMITTED",
                "UNDER_REVIEW",
                "APPROVED",
                "REJECTED",
                "IN_PROGRESS",
                "COMPLETED",
            ],
            "decisions": [
                "DRAFT",
                "SUBMITTED",
                "UNDER_REVIEW",
                "APPROVED",
                "REJECTED",
                "IMPLEMENTED",
                "CLOSED",
            ],
            "escalations": [
                "OPEN",
                "ACKNOWLEDGED",
                "UNDER_REVIEW",
                "ACTION_REQUIRED",
                "RESOLVED",
                "CLOSED",
            ],
            "effectiveness": [
                "EFFECTIVE",
                "PARTIALLY_EFFECTIVE",
                "NOT_EFFECTIVE",
                "INCONCLUSIVE",
                "NOT_ASSESSED",
            ],
        },
    }


@router.put("/options/{category}")
def update_management_options(
    category: str,
    payload: ConfiguredOptionsUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "settings:manage")
    option_category = CONFIGURABLE_OPTIONS.get(category)
    if not option_category:
        raise _fail(
            404, "OPTION_CATEGORY_NOT_FOUND", "This management option category is not configurable."
        )
    codes = [item.code for item in payload.options]
    if len(codes) != len(set(codes)):
        raise _fail(422, "DUPLICATE_OPTION", "Option codes must be unique within a category.")
    existing = {
        item.code: item
        for item in db.scalars(
            select(StrategicManagementOption).where(
                StrategicManagementOption.category == option_category
            )
        ).all()
    }
    for row in existing.values():
        row.enabled = False
    for order, item in enumerate(payload.options):
        row = existing.get(item.code)
        if row is None:
            row = StrategicManagementOption(
                category=option_category, code=item.code, label=item.label
            )
            db.add(row)
        row.label = item.label
        row.sort_order = order
        row.enabled = True
    _audit(
        db,
        request,
        actor,
        "strategic.options.updated",
        uuid4(),
        {"category": category, "codes": codes},
    )
    _commit(db)
    return {
        "category": category,
        "options": [
            {"value": item.code, "label": item.label}
            for item in _configured_options(db, option_category)
        ],
    }


@router.get("/dashboard")
def dashboard(actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    interventions = db.scalars(select(ManagementIntervention)).all()
    actions = db.scalars(select(CorrectiveAction)).all()
    plans = db.scalars(select(PerformanceImprovementPlan)).all()
    escalations = db.scalars(select(PerformanceEscalation)).all()
    assessments = _latest_assessments(db)
    latest_outcome = {assessment.intervention_id: assessment.outcome for assessment in assessments}
    active_actions = [row for row in actions if row.status not in {"VERIFIED", "CANCELLED"}]
    attention: list[dict[str, object]] = []
    for action in active_actions:
        if (
            action.status in {"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}
            and action.due_date < date.today()
        ):
            attention.append(
                {
                    "type": "overdue_action",
                    "id": str(action.id),
                    "reference": action.reference,
                    "title": action.title,
                    "due_date": action.due_date.isoformat(),
                    "route": "/management/corrective-actions",
                }
            )
        elif (action.due_date - date.today()).days <= 14:
            attention.append(
                {
                    "type": "action_due",
                    "id": str(action.id),
                    "reference": action.reference,
                    "title": action.title,
                    "due_date": action.due_date.isoformat(),
                    "route": "/management/corrective-actions",
                }
            )
        if action.status == "PENDING_REVIEW":
            attention.append(
                {
                    "type": "action_verification",
                    "id": str(action.id),
                    "reference": action.reference,
                    "title": action.title,
                    "route": "/management/corrective-actions",
                }
            )
    for escalation in escalations:
        if escalation.status not in {"RESOLVED", "CLOSED"}:
            attention.append(
                {
                    "type": "escalation",
                    "id": str(escalation.id),
                    "reference": escalation.reference,
                    "title": escalation.title,
                    "risk_level": escalation.risk_level,
                    "route": "/management/escalations",
                }
            )
    for plan in plans:
        if plan.status in {"SUBMITTED", "UNDER_REVIEW"}:
            attention.append(
                {
                    "type": "plan_review",
                    "id": str(plan.id),
                    "reference": plan.reference,
                    "title": plan.title,
                    "route": "/management/improvement-plans",
                }
            )
    for intervention in interventions:
        if intervention.status in ACTIVE_INTERVENTIONS:
            days_left = (intervention.target_completion_date - date.today()).days
            if 0 <= days_left <= 14:
                attention.append(
                    {
                        "type": "intervention_due",
                        "id": str(intervention.id),
                        "reference": intervention.reference,
                        "title": intervention.title,
                        "due_date": intervention.target_completion_date.isoformat(),
                        "route": f"/management/interventions/{intervention.id}",
                    }
                )
    visible_risks = []
    for risk in db.scalars(
        select(PerformanceRiskAlert).order_by(PerformanceRiskAlert.created_at.desc()).limit(100)
    ).all():
        result = (
            db.get(ForecastResult, risk.forecast_result_id) if risk.forecast_result_id else None
        )
        if result and _forecast_visible(db, actor, result):
            visible_risks.append(risk)
            if risk.risk_level.casefold() in {"high", "critical"}:
                attention.append(
                    {
                        "type": "critical_performance_risk",
                        "id": str(risk.id),
                        "title": risk.reason,
                        "indicator_id": risk.indicator_id,
                        "risk_level": risk.risk_level,
                        "route": f"/predictive-analytics/indicators/{risk.indicator_id}"
                        if risk.indicator_id
                        else "/predictive-analytics/risks",
                    }
                )
    programme_rows = []
    for programme in PROGRAMMES:
        pi = [row for row in interventions if row.programme.casefold() == programme.casefold()]
        pa = [row for row in actions if row.programme.casefold() == programme.casefold()]
        programme_rows.append(
            {
                "programme": programme,
                "active_interventions": sum(row.status in ACTIVE_INTERVENTIONS for row in pi),
                "open_actions": sum(row.status not in {"VERIFIED", "CANCELLED"} for row in pa),
                "overdue_actions": sum(
                    row.status in {"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}
                    and row.due_date < date.today()
                    for row in pa
                ),
                "high_priority_issues": sum(
                    row.priority in {"HIGH", "CRITICAL"} and row.status in ACTIVE_INTERVENTIONS
                    for row in pi
                ),
                "completed_interventions": sum(
                    row.status in {"COMPLETED", "VERIFIED", "CLOSED"} for row in pi
                ),
                "effective_interventions": sum(
                    latest_outcome.get(row.id) == "EFFECTIVE" for row in pi
                ),
            }
        )
    return {
        "kpis": {
            "active_interventions": sum(
                row.status in ACTIVE_INTERVENTIONS for row in interventions
            ),
            "open_actions": sum(row.status not in {"VERIFIED", "CANCELLED"} for row in actions),
            "overdue_actions": sum(
                row.status in {"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}
                and row.due_date < date.today()
                for row in actions
            ),
            "improvement_plans_in_progress": sum(row.status == "IN_PROGRESS" for row in plans),
            "critical_escalations": sum(
                row.status not in {"RESOLVED", "CLOSED"} and row.risk_level == "CRITICAL"
                for row in escalations
            ),
            "completed_interventions": sum(
                row.status in {"COMPLETED", "VERIFIED", "CLOSED"} for row in interventions
            ),
            "awaiting_review": sum(
                row.status in {"SUBMITTED", "UNDER_REVIEW"} for row in interventions
            ),
            "measurable_improvement": sum(
                value == "EFFECTIVE" for value in latest_outcome.values()
            ),
            "without_measurable_improvement": sum(
                value == "NOT_EFFECTIVE" for value in latest_outcome.values()
            ),
        },
        "programmes": programme_rows,
        "attention": attention[:100],
        "predictive_risks": [
            {
                "id": str(row.id),
                "forecast_result_id": str(row.forecast_result_id)
                if row.forecast_result_id
                else None,
                "title": row.reason,
                "indicator_id": row.indicator_id,
                "programme": row.programme,
                "risk_level": row.risk_level,
                "route": f"/predictive-analytics/indicators/{row.indicator_id}"
                if row.indicator_id
                else "/predictive-analytics/risks",
            }
            for row in visible_risks[:20]
        ],
    }


@router.get("/interventions")
def list_interventions(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    programme: str | None = None,
    status: str | None = None,
    intervention_type: str | None = None,
    indicator_id: str | None = None,
):
    _require(actor, "strategic:read")
    return _filtered_list(
        db,
        ManagementIntervention,
        page=page,
        page_size=page_size,
        search=search,
        programme=programme,
        status=status,
        exact_filters={"intervention_type": intervention_type, "indicator_id": indicator_id},
    )


@router.post("/interventions", status_code=201)
def create_intervention(
    payload: InterventionCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.create")
    if payload.start_date > payload.target_completion_date:
        raise _fail(
            422, "DATE_RANGE_INVALID", "The completion date must be on or after the start date."
        )
    _validate_configured_option(db, "INTERVENTION_TYPE", payload.intervention_type)
    _user(db, payload.responsible_manager_id)
    snapshot = _validate_source(db, actor, payload)
    row = ManagementIntervention(
        reference=_next_reference("INT"),
        **payload.model_dump(exclude={"forecast_result_id", "risk_alert_id"}),
        forecast_result_id=payload.forecast_result_id,
        risk_alert_id=payload.risk_alert_id,
        performance_snapshot=snapshot,
        created_by=_actor_id(actor),
        status_history=[
            {
                "from": None,
                "to": "DRAFT",
                "reason": "Created",
                "user_id": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            }
        ],
    )
    db.add(row)
    db.flush()
    _audit(db, request, actor, "strategic.intervention.created", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/interventions/{item_id}")
def get_intervention(item_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    row = _intervention(db, item_id)
    milestones = db.scalars(
        select(InterventionMilestone)
        .where(InterventionMilestone.intervention_id == item_id)
        .order_by(InterventionMilestone.due_date)
    ).all()
    progress = db.scalars(
        select(InterventionProgressUpdate)
        .where(InterventionProgressUpdate.intervention_id == item_id)
        .order_by(InterventionProgressUpdate.created_at.desc())
    ).all()
    actions = db.scalars(
        select(CorrectiveAction)
        .where(CorrectiveAction.intervention_id == item_id)
        .order_by(CorrectiveAction.due_date)
    ).all()
    decisions = db.scalars(
        select(ManagementDecision)
        .where(ManagementDecision.intervention_id == item_id)
        .order_by(ManagementDecision.decision_date.desc())
    ).all()
    return {
        "intervention": _record(row, db),
        "milestones": [_record(item, db) for item in milestones],
        "progress_updates": [_record(item, db) for item in progress],
        "actions": [_record(item, db) for item in actions],
        "decisions": [_record(item, db) for item in decisions],
    }


@router.patch("/interventions/{item_id}")
def update_intervention(
    item_id: UUID,
    payload: InterventionUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.manage")
    row = _intervention(db, item_id)
    if row.status not in {"DRAFT", "REJECTED"}:
        raise _fail(
            409, "INTERVENTION_LOCKED", "Only draft or rejected interventions can be edited."
        )
    values = payload.model_dump(exclude_unset=True)
    if "responsible_manager_id" in values and values["responsible_manager_id"]:
        _user(db, values["responsible_manager_id"])
    if values.get("start_date", row.start_date) > values.get(
        "target_completion_date", row.target_completion_date
    ):
        raise _fail(
            422, "DATE_RANGE_INVALID", "The completion date must be on or after the start date."
        )
    for key, value in values.items():
        setattr(row, key, value)
    _audit(db, request, actor, "strategic.intervention.updated", row.id, {"fields": list(values)})
    _commit(db)
    return _record(row, db)


def _change_intervention(
    item_id: UUID,
    target: str,
    payload: TransitionInput,
    request: Request,
    actor: Actor,
    db: Session,
):
    row = _intervention(db, item_id)
    _transition(row, target, payload.reason, actor)
    _audit(
        db,
        request,
        actor,
        f"strategic.intervention.{target.casefold()}",
        row.id,
        {"reason": payload.reason},
    )
    _commit(db)
    return _record(row, db)


@router.post("/interventions/{item_id}/submit")
def submit_intervention(
    item_id: UUID,
    payload: TransitionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.manage")
    return _change_intervention(item_id, "SUBMITTED", payload, request, actor, db)


@router.post("/interventions/{item_id}/approve")
def approve_intervention(
    item_id: UUID,
    payload: TransitionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:approve")
    return _change_intervention(item_id, "APPROVED", payload, request, actor, db)


@router.post("/interventions/{item_id}/transition")
def transition_intervention(
    item_id: UUID,
    payload: LifecycleInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    if payload.target_status in {"VERIFIED", "CLOSED"}:
        _require(actor, "strategic:approve")
    else:
        _require(actor, "strategic:intervention.manage")
    return _change_intervention(
        item_id,
        payload.target_status,
        TransitionInput(reason=payload.reason),
        request,
        actor,
        db,
    )


@router.post("/interventions/{item_id}/update-progress")
def add_progress(
    item_id: UUID,
    payload: ProgressInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.manage")
    row = _intervention(db, item_id)
    if row.status not in {"IN_PROGRESS", "ON_HOLD"}:
        raise _fail(
            409,
            "INTERVENTION_NOT_ACTIVE",
            "Progress updates require an in-progress or on-hold intervention.",
        )
    update = InterventionProgressUpdate(
        intervention_id=row.id, **payload.model_dump(), created_by=_actor_id(actor)
    )
    db.add(update)
    _audit(
        db,
        request,
        actor,
        "strategic.intervention.progress_added",
        row.id,
        {"progress": payload.progress},
    )
    _commit(db)
    return _record(update, db)


@router.post("/interventions/{item_id}/milestones", status_code=201)
def add_milestone(
    item_id: UUID,
    payload: MilestoneInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.manage")
    intervention = _intervention(db, item_id)
    if intervention.status in {"CLOSED", "REJECTED"}:
        raise _fail(409, "INTERVENTION_CLOSED", "Milestones cannot be added to this intervention.")
    milestone = InterventionMilestone(
        intervention_id=item_id,
        created_by=_actor_id(actor),
        status_history=[
            {
                "from": None,
                "to": "NOT_STARTED",
                "reason": "Created",
                "user_id": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            }
        ],
        **payload.model_dump(),
    )
    db.add(milestone)
    _audit(db, request, actor, "strategic.intervention.milestone_added", item_id)
    _commit(db)
    return _record(milestone, db)


@router.patch("/milestones/{item_id}")
def update_milestone(
    item_id: UUID,
    payload: MilestoneUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:intervention.manage")
    row = db.get(InterventionMilestone, item_id)
    if not row:
        raise _fail(404, "MILESTONE_NOT_FOUND", "Intervention milestone not found.")
    allowed = {"NOT_STARTED": {"IN_PROGRESS"}, "IN_PROGRESS": {"COMPLETED"}, "COMPLETED": set()}
    if payload.status not in allowed.get(row.status, set()):
        raise _fail(
            409,
            "INVALID_TRANSITION",
            f"Cannot move milestone from {row.status} to {payload.status}.",
        )
    old = row.status
    row.status = payload.status
    if payload.status == "COMPLETED":
        row.completed_at = datetime.now().astimezone()
    row.status_history = [
        *row.status_history,
        {
            "from": old,
            "to": row.status,
            "reason": payload.reason,
            "user_id": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(db, request, actor, "strategic.intervention.milestone_updated", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/actions")
def list_actions(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    programme: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    assignee: UUID | None = None,
    due_before: date | None = None,
):
    _require(actor, "strategic:read")
    return _filtered_list(
        db,
        CorrectiveAction,
        page=page,
        page_size=page_size,
        search=search,
        programme=programme,
        status=status,
        priority=priority,
        assignee=assignee,
        due_before=due_before,
    )


@router.post("/actions", status_code=201)
def create_action(
    payload: ActionCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:action.manage")
    if payload.start_date > payload.due_date:
        raise _fail(422, "DATE_RANGE_INVALID", "The due date must be on or after the start date.")
    _user(db, payload.assigned_user_id)
    _user(db, payload.responsible_manager_id)
    if payload.intervention_id:
        parent = _intervention(db, payload.intervention_id)
        if payload.programme.casefold() != parent.programme.casefold():
            raise _fail(422, "PROGRAMME_MISMATCH", "Action programme must match its intervention.")
    row = CorrectiveAction(
        reference=_next_reference("ACT"), **payload.model_dump(), created_by=_actor_id(actor)
    )
    db.add(row)
    db.flush()
    db.add(
        CorrectiveActionEvent(
            action_id=row.id,
            event_type="CREATED",
            to_status=row.status,
            comment="Action created",
            created_by=_actor_id(actor),
        )
    )
    _audit(db, request, actor, "strategic.action.created", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/actions/{item_id}")
def get_action(item_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    row = _action(db, item_id)
    history = db.scalars(
        select(CorrectiveActionEvent)
        .where(CorrectiveActionEvent.action_id == item_id)
        .order_by(CorrectiveActionEvent.created_at.desc())
    ).all()
    return {"action": _record(row, db), "history": [_record(event, db) for event in history]}


@router.patch("/actions/{item_id}")
def update_action(
    item_id: UUID,
    payload: ActionUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:action.manage")
    row = _action(db, item_id)
    if row.status in {"VERIFIED", "CANCELLED"}:
        raise _fail(409, "ACTION_LOCKED", "Verified or cancelled actions cannot be edited.")
    values = payload.model_dump(exclude_unset=True)
    if "assigned_user_id" in values and values["assigned_user_id"]:
        _user(db, values["assigned_user_id"])
        if values["assigned_user_id"] != row.assigned_user_id:
            _require(actor, "strategic:assign")
            db.add(
                CorrectiveActionEvent(
                    action_id=row.id,
                    event_type="REASSIGNED",
                    comment="Assignee changed",
                    evidence=[
                        {
                            "previous_assignee": str(row.assigned_user_id),
                            "new_assignee": str(values["assigned_user_id"]),
                        }
                    ],
                    created_by=_actor_id(actor),
                )
            )
    if "responsible_manager_id" in values and values["responsible_manager_id"]:
        _user(db, values["responsible_manager_id"])
    if values.get("status") == "CANCELLED":
        _require(actor, "strategic:approve")
    if values.get("status") and values["status"] != row.status:
        if values["status"] == "IN_PROGRESS" and row.status not in {"NOT_STARTED", "BLOCKED"}:
            raise _fail(
                409,
                "INVALID_TRANSITION",
                "This action cannot move to in-progress from its current status.",
            )
        if values["status"] == "BLOCKED" and row.status not in {"NOT_STARTED", "IN_PROGRESS"}:
            raise _fail(
                409, "INVALID_TRANSITION", "This action cannot be blocked from its current status."
            )
        db.add(
            CorrectiveActionEvent(
                action_id=row.id,
                event_type="STATUS_CHANGED",
                from_status=row.status,
                to_status=values["status"],
                created_by=_actor_id(actor),
            )
        )
    for key, value in values.items():
        setattr(row, key, value)
    _audit(db, request, actor, "strategic.action.updated", row.id, {"fields": list(values)})
    _commit(db)
    return _record(row, db)


@router.post("/actions/{item_id}/submit-for-review")
def submit_action(
    item_id: UUID,
    payload: TransitionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:action.manage")
    row = _action(db, item_id)
    if row.status not in {"IN_PROGRESS", "BLOCKED", "NOT_STARTED"}:
        raise _fail(409, "INVALID_TRANSITION", "Only an open action can be submitted for review.")
    old = row.status
    row.status = "PENDING_REVIEW"
    db.add(
        CorrectiveActionEvent(
            action_id=row.id,
            event_type="SUBMITTED_FOR_REVIEW",
            from_status=old,
            to_status=row.status,
            comment=payload.reason,
            created_by=_actor_id(actor),
        )
    )
    _audit(db, request, actor, "strategic.action.submitted_for_review", row.id)
    _commit(db)
    return _record(row, db)


@router.post("/actions/{item_id}/verify")
def verify_action(
    item_id: UUID,
    payload: ActionReview,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    row = _action(db, item_id)
    _require(actor, "strategic:action.verify")
    if row.status != "PENDING_REVIEW":
        raise _fail(409, "ACTION_NOT_PENDING", "Only an action awaiting review can be verified.")
    target = {"VERIFIED": "VERIFIED", "REJECTED": "IN_PROGRESS", "MORE_EVIDENCE": "IN_PROGRESS"}[
        payload.decision
    ]
    if payload.decision == "VERIFIED" and row.evidence_requirements and not payload.evidence:
        raise _fail(422, "EVIDENCE_REQUIRED", "Provide completion evidence before verification.")
    old = row.status
    row.status = target
    if target == "VERIFIED":
        row.progress = 100
    db.add(
        CorrectiveActionEvent(
            action_id=row.id,
            event_type=payload.decision,
            from_status=old,
            to_status=target,
            comment=payload.comment,
            evidence=payload.evidence,
            created_by=_actor_id(actor),
        )
    )
    _audit(db, request, actor, f"strategic.action.{payload.decision.casefold()}", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/improvement-plans")
def list_improvement_plans(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    programme: str | None = None,
    status: str | None = None,
):
    _require(actor, "strategic:read")
    return _filtered_list(
        db,
        PerformanceImprovementPlan,
        page=page,
        page_size=page_size,
        search=search,
        programme=programme,
        status=status,
    )


@router.post("/improvement-plans", status_code=201)
def create_improvement_plan(
    payload: ImprovementPlanCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:plan.manage")
    if payload.start_date > payload.end_date:
        raise _fail(422, "DATE_RANGE_INVALID", "Plan end date must be on or after its start date.")
    _user(db, payload.responsible_manager_id)
    row = PerformanceImprovementPlan(
        reference=_next_reference("PIP"),
        **payload.model_dump(),
        created_by=_actor_id(actor),
        history=[
            {
                "from": None,
                "to": "DRAFT",
                "reason": "Created",
                "by": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            }
        ],
    )
    db.add(row)
    db.flush()
    _audit(db, request, actor, "strategic.improvement_plan.created", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/improvement-plans/{item_id}")
def get_improvement_plan(item_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    row = db.get(PerformanceImprovementPlan, item_id)
    if not row:
        raise _fail(404, "PLAN_NOT_FOUND", "Improvement plan not found.")
    milestones = db.scalars(
        select(ImprovementPlanMilestone)
        .where(ImprovementPlanMilestone.plan_id == item_id)
        .order_by(ImprovementPlanMilestone.due_date)
    ).all()
    return {
        "plan": _record(row, db),
        "milestones": [_record(milestone, db) for milestone in milestones],
    }


@router.post("/improvement-plans/{item_id}/milestones", status_code=201)
def create_plan_milestone(
    item_id: UUID,
    payload: PlanMilestoneCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:plan.manage")
    plan = db.get(PerformanceImprovementPlan, item_id)
    if not plan:
        raise _fail(404, "PLAN_NOT_FOUND", "Improvement plan not found.")
    if plan.status in {"COMPLETED", "REJECTED"}:
        raise _fail(409, "PLAN_CLOSED", "Milestones cannot be added to this plan.")
    now = datetime.now().astimezone().isoformat()
    milestone = ImprovementPlanMilestone(
        plan_id=item_id,
        created_by=_actor_id(actor),
        history=[
            {
                "from": None,
                "to": "NOT_STARTED",
                "reason": "Created",
                "by": str(_actor_id(actor)),
                "at": now,
            }
        ],
        **payload.model_dump(),
    )
    db.add(milestone)
    db.flush()
    _audit(db, request, actor, "strategic.improvement_plan.milestone_added", milestone.id)
    _commit(db)
    return _record(milestone, db)


@router.patch("/improvement-plan-milestones/{item_id}")
def update_plan_milestone(
    item_id: UUID,
    payload: PlanMilestoneUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:plan.manage")
    milestone = db.get(ImprovementPlanMilestone, item_id)
    if not milestone:
        raise _fail(404, "MILESTONE_NOT_FOUND", "Improvement plan milestone not found.")
    allowed = {"NOT_STARTED": {"IN_PROGRESS"}, "IN_PROGRESS": {"COMPLETED"}, "COMPLETED": set()}
    if payload.status not in allowed.get(milestone.status, set()):
        raise _fail(409, "INVALID_TRANSITION", "The milestone cannot move to that status.")
    old = milestone.status
    milestone.status = payload.status
    if payload.status == "COMPLETED":
        milestone.completed_at = datetime.now().astimezone()
    milestone.history = [
        *milestone.history,
        {
            "from": old,
            "to": payload.status,
            "reason": payload.reason,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(db, request, actor, "strategic.improvement_plan.milestone_updated", milestone.id)
    _commit(db)
    return _record(milestone, db)


@router.patch("/improvement-plans/{item_id}")
def update_improvement_plan(
    item_id: UUID,
    payload: PlanUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    row = db.get(PerformanceImprovementPlan, item_id)
    if not row:
        raise _fail(404, "PLAN_NOT_FOUND", "Improvement plan not found.")
    values = payload.model_dump(exclude_unset=True)
    if values.get("status") in {"APPROVED", "REJECTED"}:
        _require(actor, "strategic:approve")
    else:
        _require(actor, "strategic:plan.manage")
    requested = values.pop("review_comment", None)
    if requested:
        row.review_comments = [
            *row.review_comments,
            {
                "comment": requested,
                "by": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            },
        ]
    if "status" in values:
        allowed = {
            "DRAFT": {"SUBMITTED"},
            "SUBMITTED": {"UNDER_REVIEW", "APPROVED", "REJECTED"},
            "UNDER_REVIEW": {"APPROVED", "REJECTED"},
            "APPROVED": {"IN_PROGRESS"},
            "IN_PROGRESS": {"COMPLETED"},
            "REJECTED": {"DRAFT"},
            "COMPLETED": set(),
        }
        if values["status"] not in allowed.get(row.status, set()):
            raise _fail(
                409,
                "INVALID_TRANSITION",
                f"Cannot move plan from {row.status} to {values['status']}.",
            )
        row.history = [
            *row.history,
            {
                "from": row.status,
                "to": values["status"],
                "reason": requested or "Status updated",
                "by": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            },
        ]
    for key, value in values.items():
        setattr(row, key, value)
    _audit(
        db, request, actor, "strategic.improvement_plan.updated", row.id, {"fields": list(values)}
    )
    _commit(db)
    return _record(row, db)


def _assignment_target(db: Session, target_type: str, target_id: UUID):
    model = {
        "INTERVENTION": ManagementIntervention,
        "ACTION": CorrectiveAction,
        "IMPROVEMENT_PLAN": PerformanceImprovementPlan,
        "ESCALATION": PerformanceEscalation,
    }.get(target_type)
    if not model:
        raise _fail(422, "TARGET_TYPE_INVALID", "Choose a supported assignment target.")
    row = db.get(model, target_id)
    if not row:
        raise _fail(404, "ASSIGNMENT_TARGET_NOT_FOUND", "The responsibility target does not exist.")
    return row


@router.get("/accountability")
def accountability(
    actor: OnboardedActor,
    db: DbSession,
    assigned_user_id: UUID | None = None,
    programme: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    _require(actor, "strategic:read")
    stmt = select(ResponsibilityAssignment).order_by(
        ResponsibilityAssignment.due_date.asc().nullslast(),
        ResponsibilityAssignment.created_at.desc(),
    )
    if assigned_user_id:
        stmt = stmt.where(ResponsibilityAssignment.assigned_user_id == assigned_user_id)
    if status:
        stmt = stmt.where(ResponsibilityAssignment.status == status)
    all_rows = db.scalars(stmt).all()
    items = []
    for assignment in all_rows:
        target = _assignment_target(db, assignment.target_type, assignment.target_id)
        if programme and getattr(target, "programme", "").casefold() != programme.casefold():
            continue
        item = _record(assignment, db)
        item["target_reference"] = getattr(target, "reference", str(assignment.target_id))
        item["target_title"] = getattr(target, "title", "")
        item["programme"] = getattr(target, "programme", None)
        items.append(item)
    total = len(items)
    page_items = items[(page - 1) * page_size : page * page_size]
    return {
        "items": page_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "summary": {
            "active": sum(row.status == "ACTIVE" for row in items),
            "completed": sum(row.status == "COMPLETED" for row in items),
            "cancelled": sum(row.status == "CANCELLED" for row in items),
            "overdue": sum(
                row.status == "ACTIVE"
                and row.get("due_date")
                and row["due_date"] < date.today().isoformat()
                for row in items
            ),
        },
    }


@router.post("/assignments", status_code=201)
def create_assignment(
    payload: AssignmentCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:assign")
    _user(db, payload.assigned_user_id)
    if payload.responsible_manager_id:
        _user(db, payload.responsible_manager_id)
    target = _assignment_target(db, payload.target_type, payload.target_id)
    now = datetime.now().astimezone().isoformat()
    entry = {
        "assigned_user_id": str(payload.assigned_user_id),
        "reason": payload.reason,
        "by": str(_actor_id(actor)),
        "at": now,
    }
    row = ResponsibilityAssignment(
        target_type=payload.target_type,
        target_id=payload.target_id,
        assigned_user_id=payload.assigned_user_id,
        responsible_manager_id=payload.responsible_manager_id,
        supporting_team=payload.supporting_team,
        due_date=payload.due_date,
        status="ACTIVE",
        history=[entry],
        assigned_by=_actor_id(actor),
    )
    if isinstance(target, CorrectiveAction):
        target.assigned_user_id = payload.assigned_user_id
        target.responsible_manager_id = (
            payload.responsible_manager_id or target.responsible_manager_id
        )
        target.due_date = payload.due_date or target.due_date
        db.add(
            CorrectiveActionEvent(
                action_id=target.id,
                event_type="ASSIGNED",
                evidence=[entry],
                created_by=_actor_id(actor),
            )
        )
    db.add(row)
    db.flush()
    _audit(
        db,
        request,
        actor,
        "strategic.responsibility.assigned",
        row.id,
        {"target_type": payload.target_type, "target_id": str(payload.target_id)},
    )
    _commit(db)
    return _record(row, db)


@router.patch("/assignments/{item_id}")
def update_assignment(
    item_id: UUID,
    payload: AssignmentUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:assign")
    row = db.get(ResponsibilityAssignment, item_id)
    if not row:
        raise _fail(404, "ASSIGNMENT_NOT_FOUND", "Responsibility assignment not found.")
    values = payload.model_dump(exclude_unset=True)
    reason = values.pop("reason")
    if values.get("assigned_user_id"):
        _user(db, values["assigned_user_id"])
    previous = str(row.assigned_user_id)
    for key, value in values.items():
        setattr(row, key, value)
    row.history = [
        *row.history,
        {
            "previous_assignee": previous,
            "new_assignee": str(row.assigned_user_id),
            "reason": reason,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    target = _assignment_target(db, row.target_type, row.target_id)
    if isinstance(target, CorrectiveAction):
        target.assigned_user_id = row.assigned_user_id
        if row.responsible_manager_id:
            target.responsible_manager_id = row.responsible_manager_id
        if row.due_date:
            target.due_date = row.due_date
        db.add(
            CorrectiveActionEvent(
                action_id=target.id,
                event_type="REASSIGNED",
                evidence=[row.history[-1]],
                created_by=_actor_id(actor),
            )
        )
    _audit(db, request, actor, "strategic.responsibility.reassigned", row.id, {"reason": reason})
    _commit(db)
    return _record(row, db)


@router.get("/decisions")
def list_decisions(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    programme: str | None = None,
    status: str | None = None,
):
    _require(actor, "strategic:read")
    return _filtered_list(
        db,
        ManagementDecision,
        page=page,
        page_size=page_size,
        search=search,
        programme=programme,
        status=status,
    )


@router.post("/decisions", status_code=201)
def create_decision(
    payload: DecisionCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:decision.manage")
    _validate_configured_option(db, "DECISION_CATEGORY", payload.category)
    _user(db, payload.decision_owner_id)
    if payload.approving_authority_id:
        _user(db, payload.approving_authority_id)
    if payload.intervention_id:
        _intervention(db, payload.intervention_id)
    row = ManagementDecision(
        reference=_next_reference("DEC"),
        **payload.model_dump(),
        status="DRAFT",
        history=[
            {
                "to": "DRAFT",
                "by": str(_actor_id(actor)),
                "at": datetime.now().astimezone().isoformat(),
            }
        ],
        created_by=_actor_id(actor),
    )
    db.add(row)
    db.flush()
    _audit(db, request, actor, "strategic.decision.created", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/decisions/{item_id}")
def get_decision(item_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    row = db.get(ManagementDecision, item_id)
    if not row:
        raise _fail(404, "DECISION_NOT_FOUND", "Management decision not found.")
    return _record(row, db)


@router.post("/decisions/{item_id}/submit")
def submit_decision(
    item_id: UUID,
    payload: TransitionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:decision.manage")
    row = db.get(ManagementDecision, item_id)
    if not row:
        raise _fail(404, "DECISION_NOT_FOUND", "Management decision not found.")
    if row.status != "DRAFT":
        raise _fail(409, "INVALID_TRANSITION", "Only a draft decision can be submitted.")
    row.status = "SUBMITTED"
    row.history = [
        *row.history,
        {
            "from": "DRAFT",
            "to": "SUBMITTED",
            "reason": payload.reason,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(db, request, actor, "strategic.decision.submitted", row.id)
    _commit(db)
    return _record(row, db)


@router.post("/decisions/{item_id}/approve")
def approve_decision(
    item_id: UUID,
    payload: TransitionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:approve")
    row = db.get(ManagementDecision, item_id)
    if not row:
        raise _fail(404, "DECISION_NOT_FOUND", "Management decision not found.")
    if row.status not in {"SUBMITTED", "UNDER_REVIEW"}:
        raise _fail(409, "INVALID_TRANSITION", "Only a submitted decision can be approved.")
    row.status = "APPROVED"
    row.history = [
        *row.history,
        {
            "from": row.history[-1].get("to", "SUBMITTED"),
            "to": "APPROVED",
            "reason": payload.reason,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(db, request, actor, "strategic.decision.approved", row.id)
    _commit(db)
    return _record(row, db)


@router.post("/decisions/{item_id}/transition")
def transition_decision(
    item_id: UUID,
    payload: LifecycleInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    if payload.target_status == "REJECTED":
        _require(actor, "strategic:approve")
    else:
        _require(actor, "strategic:decision.manage")
    row = db.get(ManagementDecision, item_id)
    if not row:
        raise _fail(404, "DECISION_NOT_FOUND", "Management decision not found.")
    allowed = {
        "SUBMITTED": {"UNDER_REVIEW", "REJECTED"},
        "UNDER_REVIEW": {"REJECTED"},
        "APPROVED": {"IMPLEMENTED"},
        "IMPLEMENTED": {"CLOSED"},
    }
    if payload.target_status not in allowed.get(row.status, set()):
        raise _fail(
            409,
            "INVALID_TRANSITION",
            f"Cannot move decision from {row.status} to {payload.target_status}.",
        )
    old = row.status
    row.status = payload.target_status
    if row.status == "IMPLEMENTED":
        row.implementation_status = "IMPLEMENTED"
    row.history = [
        *row.history,
        {
            "from": old,
            "to": row.status,
            "reason": payload.reason,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(
        db,
        request,
        actor,
        "strategic.decision.transitioned",
        row.id,
        {"from": old, "to": row.status},
    )
    _commit(db)
    return _record(row, db)


@router.get("/escalations")
def list_escalations(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    programme: str | None = None,
    status: str | None = None,
    risk_level: str | None = None,
    due_before: date | None = None,
):
    _require(actor, "strategic:read")
    return _filtered_list(
        db,
        PerformanceEscalation,
        page=page,
        page_size=page_size,
        search=search,
        programme=programme,
        status=status,
        due_before=due_before,
        exact_filters={"risk_level": risk_level},
    )


@router.post("/escalations", status_code=201)
def create_escalation(
    payload: EscalationCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:escalation.manage")
    if payload.escalation_date > payload.resolution_date:
        raise _fail(
            422, "DATE_RANGE_INVALID", "Resolution date must be on or after the escalation date."
        )
    _user(db, payload.responsible_manager_id)
    if payload.intervention_id:
        _intervention(db, payload.intervention_id)
    if payload.risk_alert_id:
        alert = db.get(PerformanceRiskAlert, payload.risk_alert_id)
        if not alert:
            raise _fail(422, "RISK_NOT_FOUND", "The linked Phase 8 risk alert does not exist.")
        linked_result = (
            db.get(ForecastResult, alert.forecast_result_id) if alert.forecast_result_id else None
        )
        if not linked_result or not _forecast_visible(db, actor, linked_result):
            raise _fail(
                404,
                "RISK_NOT_FOUND",
                "The linked Phase 8 risk alert is outside your authorised data scope.",
            )
        if payload.indicator_id and alert.indicator_id != payload.indicator_id:
            raise _fail(
                422, "SOURCE_MISMATCH", "The risk alert does not match the selected indicator."
            )
    now = datetime.now().astimezone().isoformat()
    row = PerformanceEscalation(
        reference=_next_reference("ESC"),
        **payload.model_dump(),
        status="OPEN",
        history=[{"to": "OPEN", "by": str(_actor_id(actor)), "at": now}],
        created_by=_actor_id(actor),
    )
    db.add(row)
    db.flush()
    _audit(db, request, actor, "strategic.escalation.created", row.id)
    _commit(db)
    return _record(row, db)


@router.get("/escalations/{item_id}")
def get_escalation(item_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    row = db.get(PerformanceEscalation, item_id)
    if not row:
        raise _fail(404, "ESCALATION_NOT_FOUND", "Escalation not found.")
    return _record(row, db)


@router.post("/escalations/{item_id}/resolve")
def update_escalation(
    item_id: UUID,
    payload: EscalationUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:escalation.manage")
    row = db.get(PerformanceEscalation, item_id)
    if not row:
        raise _fail(404, "ESCALATION_NOT_FOUND", "Escalation not found.")
    allowed = {
        "OPEN": {"ACKNOWLEDGED", "UNDER_REVIEW", "ACTION_REQUIRED", "RESOLVED"},
        "ACKNOWLEDGED": {"UNDER_REVIEW", "ACTION_REQUIRED", "RESOLVED"},
        "UNDER_REVIEW": {"ACTION_REQUIRED", "RESOLVED"},
        "ACTION_REQUIRED": {"UNDER_REVIEW", "RESOLVED"},
        "RESOLVED": {"CLOSED"},
        "CLOSED": set(),
    }
    if payload.status not in allowed.get(row.status, set()):
        raise _fail(
            409,
            "INVALID_TRANSITION",
            f"Cannot move escalation from {row.status} to {payload.status}.",
        )
    old = row.status
    row.status = payload.status
    row.history = [
        *row.history,
        {
            "from": old,
            "to": row.status,
            "reason": payload.reason,
            "comment": payload.comment,
            "evidence": payload.evidence,
            "by": str(_actor_id(actor)),
            "at": datetime.now().astimezone().isoformat(),
        },
    ]
    _audit(
        db, request, actor, "strategic.escalation.updated", row.id, {"from": old, "to": row.status}
    )
    _commit(db)
    return _record(row, db)


def _decimal_or_none(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(value)
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _latest_assessments(db: Session) -> list[InterventionEffectivenessAssessment]:
    rows = db.scalars(
        select(InterventionEffectivenessAssessment).order_by(
            InterventionEffectivenessAssessment.assessed_at.desc()
        )
    ).all()
    seen: set[UUID] = set()
    latest = []
    for row in rows:
        if row.intervention_id not in seen:
            latest.append(row)
            seen.add(row.intervention_id)
    return latest


@router.get("/effectiveness/overview")
def effectiveness_overview(actor: OnboardedActor, db: DbSession):
    _require(actor, "strategic:read")
    interventions = db.scalars(select(ManagementIntervention)).all()
    assessments = _latest_assessments(db)
    by_intervention = {item.intervention_id: item for item in assessments}
    outcomes = [
        by_intervention.get(item.id).outcome if item.id in by_intervention else "NOT_ASSESSED"
        for item in interventions
    ]

    def group_outcomes(field: str) -> dict[str, dict[str, int]]:
        grouped: dict[str, dict[str, int]] = {}
        for intervention in interventions:
            key = str(getattr(intervention, field) or "Unassigned")
            outcome = (
                by_intervention[intervention.id].outcome
                if intervention.id in by_intervention
                else "NOT_ASSESSED"
            )
            counts = grouped.setdefault(key, {})
            counts[outcome] = counts.get(outcome, 0) + 1
        return grouped

    return {
        "total_interventions": len(interventions),
        "completed_interventions": sum(
            item.status in {"COMPLETED", "VERIFIED", "CLOSED"} for item in interventions
        ),
        "verified_interventions": sum(
            item.status in {"VERIFIED", "CLOSED"} for item in interventions
        ),
        "with_measurable_improvement": sum(
            item.outcome in {"EFFECTIVE", "PARTIALLY_EFFECTIVE"} for item in assessments
        ),
        "without_measurable_improvement": sum(
            item.outcome == "NOT_EFFECTIVE" for item in assessments
        ),
        "requiring_assessment": sum(
            item.status in {"COMPLETED", "VERIFIED"} and item.id not in by_intervention
            for item in interventions
        ),
        "insufficient_evidence": sum(
            item.outcome in {"INCONCLUSIVE", "NOT_ASSESSED"} for item in assessments
        ),
        "by_outcome": {
            outcome: outcomes.count(outcome)
            for outcome in (
                "EFFECTIVE",
                "PARTIALLY_EFFECTIVE",
                "NOT_EFFECTIVE",
                "INCONCLUSIVE",
                "NOT_ASSESSED",
            )
        },
        "by_programme": group_outcomes("programme"),
        "by_intervention_type": group_outcomes("intervention_type"),
    }


@router.get("/effectiveness/interventions")
def effectiveness_interventions(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    programme: str | None = None,
    outcome: str | None = None,
):
    _require(actor, "strategic:read")
    stmt = select(ManagementIntervention).order_by(ManagementIntervention.updated_at.desc())
    if programme:
        stmt = stmt.where(ManagementIntervention.programme.ilike(f"%{programme}%"))
    interventions = db.scalars(stmt).all()
    latest = {item.intervention_id: item for item in _latest_assessments(db)}
    result = []
    for item in interventions:
        assessment = latest.get(item.id)
        if outcome and (assessment.outcome if assessment else "NOT_ASSESSED") != outcome:
            continue
        row = _record(item, db)
        row["assessment"] = _record(assessment, db) if assessment else None
        row["observed_improvement"] = assessment.observed_change if assessment else None
        result.append(row)
    total = len(result)
    return {
        "items": result[(page - 1) * page_size : page * page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/effectiveness/assessments", status_code=201)
def create_effectiveness_assessment(
    payload: EffectivenessCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "strategic:effectiveness.assess")
    _validate_configured_option(db, "EFFECTIVENESS_OUTCOME", payload.outcome)
    intervention = _intervention(db, payload.intervention_id)
    if intervention.status not in {"COMPLETED", "VERIFIED", "CLOSED"}:
        raise _fail(
            409,
            "INTERVENTION_NOT_COMPLETE",
            "Assess effectiveness after an intervention is completed.",
        )
    values = payload.model_dump()
    before = _decimal_or_none(payload.before_value)
    after = _decimal_or_none(payload.after_value)
    observed = str(after - before) if before is not None and after is not None else None
    if (payload.before_value is not None and before is None) or (
        payload.after_value is not None and after is None
    ):
        raise _fail(
            422, "MEASUREMENT_INVALID", "Before and after values must be valid finite numbers."
        )
    row = InterventionEffectivenessAssessment(
        intervention_id=payload.intervention_id,
        **{key: value for key, value in values.items() if key != "intervention_id"},
        observed_change=observed,
        reviewer_id=_actor_id(actor),
    )
    db.add(row)
    db.flush()
    _audit(
        db,
        request,
        actor,
        "strategic.effectiveness.assessed",
        row.id,
        {"intervention_id": str(intervention.id), "outcome": row.outcome},
    )
    _commit(db)
    return _record(row, db)


@router.get("/exports/actions.csv")
def export_actions(
    actor: OnboardedActor, db: DbSession, programme: str | None = None, status: str | None = None
):
    _require(actor, "strategic:export")
    rows = db.scalars(select(CorrectiveAction).order_by(CorrectiveAction.due_date)).all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Action reference",
            "Action title",
            "Programme",
            "Assigned user",
            "Priority",
            "Due date",
            "Status",
            "Progress",
        ]
    )
    for row in rows:
        if programme and programme.casefold() not in row.programme.casefold():
            continue
        visible_status = (
            "OVERDUE"
            if row.status in {"NOT_STARTED", "IN_PROGRESS", "BLOCKED"}
            and row.due_date < date.today()
            else row.status
        )
        if status and status != visible_status:
            continue
        user = db.get(User, row.assigned_user_id)
        writer.writerow(
            [
                row.reference,
                row.title,
                row.programme,
                user.display_name if user else "Unavailable",
                row.priority,
                row.due_date.isoformat(),
                visible_status,
                row.progress,
            ]
        )
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=corrective-actions.csv"},
    )
