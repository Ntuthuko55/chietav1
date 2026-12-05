"""Persisted financial-year and reporting-period context."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import FinancialYear, ReportingPeriod, UserPreference
from app.schemas.identity import ReportingContextUpdate
from app.services.audit import record_event

router = APIRouter(prefix="/reporting", tags=["Application shell"])


@router.get("/financial-years")
def get_financial_years(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    if "reporting:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    years = db.scalars(
        select(FinancialYear)
        .where(FinancialYear.enabled.is_(True))
        .order_by(FinancialYear.position.desc())
    ).all()
    return [
        {"id": year.id, "label": year.label, "starts_at": year.starts_at, "ends_at": year.ends_at}
        for year in years
    ]


@router.get("/periods")
def get_reporting_periods(
    financial_year_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
) -> list[dict[str, object]]:
    if "reporting:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    periods = db.scalars(
        select(ReportingPeriod)
        .where(ReportingPeriod.financial_year_id == financial_year_id)
        .order_by(ReportingPeriod.position)
    ).all()
    return [
        {
            "id": period.id,
            "code": period.code,
            "label": period.label,
            "starts_at": period.starts_at,
            "ends_at": period.ends_at,
        }
        for period in periods
    ]


@router.get("/context")
def get_reporting_context(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    if "reporting:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    preference = db.get(UserPreference, actor.user.id)
    year = (
        db.get(FinancialYear, preference.reporting_year_id)
        if preference and preference.reporting_year_id
        else None
    )
    period = (
        db.get(ReportingPeriod, preference.reporting_period_id)
        if preference and preference.reporting_period_id
        else None
    )
    return {
        "financial_year": {"id": year.id, "label": year.label} if year else None,
        "reporting_period": {"id": period.id, "code": period.code, "label": period.label}
        if period
        else None,
        "status": "selected" if year and period else "not_selected",
    }


@router.put("/context")
def update_reporting_context(
    body: ReportingContextUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if "reporting:update" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    year = db.get(FinancialYear, body.financial_year_id)
    period = db.get(ReportingPeriod, body.reporting_period_id)
    if not year or not period or not year.enabled or period.financial_year_id != year.id:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "REPORTING_CONTEXT_INVALID",
                "message": "Select a reporting period that belongs to the chosen financial year.",
            },
        )
    preference = db.get(UserPreference, actor.user.id)
    if not preference:
        preference = UserPreference(user_id=actor.user.id)
        db.add(preference)
    preference.reporting_year_id = year.id
    preference.reporting_period_id = period.id
    record_event(
        db,
        request,
        "reporting.context_changed",
        "success",
        actor_user_id=actor.user.id,
        details={"financial_year": year.label, "period": period.code},
    )
    db.commit()
    return {
        "status": "selected",
        "financial_year": {"id": year.id, "label": year.label},
        "reporting_period": {"id": period.id, "code": period.code, "label": period.label},
    }
