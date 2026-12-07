# ruff: noqa: E501
"""Forecast, scenario, risk and traceable insight APIs."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from openpyxl import Workbook
from sqlalchemy import select

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import FinancialYear, ReportingPeriod
from app.modules.performance.intelligence_api import _rows
from app.modules.performance.models import AppIngestionRun, AppPerformanceRecord
from app.modules.performance.services.report_exports import _pdf_document
from app.modules.predictive_analytics.forecasting import MODEL_VERSION, forecast_series
from app.modules.predictive_analytics.models import (
    ForecastResult,
    ForecastRun,
    PerformanceInsight,
    PerformanceRiskAlert,
    PredictiveScenario,
)
from app.modules.predictive_analytics.schemas import ScenarioInput
from app.services.audit import record_event

router = APIRouter(prefix="/predictive-analytics", tags=["Predictive Analytics"])


def _require(actor: Actor, permission: str) -> None:
    if permission not in actor.permissions:
        raise HTTPException(
            403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )


def _decimal(value: object) -> float | None:
    try:
        return float(Decimal(str(value))) if value is not None else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def _programme_label(programme_id: str) -> str:
    names = (
        "Administration",
        "Research and Skills Planning",
        "Occupationally Directed Programmes",
        "Education and Training Quality Assurance",
    )
    if programme_id.isdigit() and int(programme_id) in range(1, 5):
        return names[int(programme_id) - 1]
    return programme_id


def _excel_safe(value: object) -> object:
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _json_result(result: ForecastResult) -> dict[str, object]:
    return {
        "id": str(result.id),
        "indicator_id": result.indicator_id,
        "indicator": result.indicator_name,
        "programme": result.programme,
        "category": result.category,
        "unit": result.unit_of_measure,
        "calculation_method": result.calculation_method,
        "annual_target": result.annual_target,
        "current_actual": result.current_actual,
        "forecast_value": result.forecast_value,
        "achievement_percentage": result.achievement_percentage,
        "shortfall_or_surplus": result.shortfall_or_surplus,
        "forecast_status": result.forecast_status,
        "method": result.method,
        "method_reason": result.method_reason,
        "sufficiency": result.sufficiency,
        "data_completeness": result.data_completeness,
        "data_quality_status": result.data_quality_status,
        "periods_remaining": result.periods_remaining,
        "historical_points": result.historical_points,
        "forecast_points": result.forecast_points,
        "evaluation": result.evaluation,
    }


def _forecast_indicator(
    db,
    all_rows: list[AppPerformanceRecord],
    ingestion_created: dict[UUID, datetime],
    year_label: str,
    through_period: str,
    period_positions: dict[tuple[str, str], int],
    year_positions: dict[str, int],
) -> tuple[dict[str, object], list[AppPerformanceRecord]]:
    current_position = period_positions[(year_label, through_period)]
    relevant = [
        row
        for row in all_rows
        if row.indicator_id
        and row.financial_year in year_positions
        and (
            row.financial_year != year_label
            or period_positions.get((year_label, row.reporting_period or ""), 10**6)
            <= current_position
        )
    ]
    grouped: dict[str, list[AppPerformanceRecord]] = {}
    for row in relevant:
        grouped.setdefault(str(row.indicator_id), []).append(row)
    if not grouped:
        return {}, []

    selected_id, candidates = next(iter(grouped.items()))
    selected_by_period: dict[tuple[str, str], AppPerformanceRecord] = {}
    for row in sorted(
        candidates,
        key=lambda item: ingestion_created.get(
            item.ingestion_run_id, datetime.min.replace(tzinfo=UTC)
        ),
    ):
        if row.financial_year and row.reporting_period:
            selected_by_period[(row.financial_year, row.reporting_period)] = row
    selected_rows = list(selected_by_period.values())
    selected_rows.sort(
        key=lambda row: (
            year_positions.get(row.financial_year or "", -1),
            period_positions.get((row.financial_year or "", row.reporting_period or ""), -1),
        )
    )
    target_rows = [row for row in selected_rows if row.financial_year == year_label]
    if not target_rows:
        return {}, []
    current_rows = [
        row
        for row in target_rows
        if period_positions.get((year_label, row.reporting_period or ""), 10**6) <= current_position
    ]
    current_row = current_rows[-1] if current_rows else target_rows[0]
    # A given indicator must keep one unit and one method; mismatches are not combined.
    compatible = [
        row
        for row in selected_rows
        if row.unit_of_measure == current_row.unit_of_measure
        and row.calculation_method == current_row.calculation_method
        and row.calculation_state == "valid"
        and row.period_actual is not None
    ]
    historical = [
        row for row in compatible if row.financial_year != year_label or row in current_rows
    ]
    invalid_rows = [
        row
        for row in selected_rows
        if row.calculation_state
        in {"invalid", "missing", "zero_denominator", "unknown_methodology"}
        or row.validation_status not in {"valid", "passed", "clean"}
    ]
    period_codes = sorted(
        {code for (fy, code), _position in period_positions.items() if fy == year_label},
        key=lambda code: period_positions[(year_label, code)],
    )
    remaining_codes = [
        code for code in period_codes if period_positions[(year_label, code)] > current_position
    ]
    expected_history_periods = sum(
        1
        for (label, code), position in period_positions.items()
        if label in year_positions
        and (
            year_positions[label] < year_positions[year_label]
            or (label == year_label and position <= current_position)
        )
    )
    additive = any(
        term in (current_row.calculation_method or "").casefold() for term in ("sum", "additive")
    )
    current_period_actuals = [
        float(row.period_actual)
        for row in current_rows
        if row.calculation_state == "valid" and row.period_actual is not None
    ]
    current_cumulative = _decimal(current_row.cumulative_actual)
    if current_cumulative is None and additive:
        current_cumulative = sum(current_period_actuals)
    observation_values = [float(row.period_actual) for row in historical]
    method_result = forecast_series(
        observation_values,
        len(remaining_codes),
        additive=additive,
        current_cumulative=current_cumulative,
        period_actuals=current_period_actuals,
    )
    target = _decimal(current_row.annual_target)
    actual = current_cumulative if additive else _decimal(current_row.period_actual)
    higher_is_better = "lower" not in (current_row.calculation_method or "").casefold()
    projected = method_result["values"]
    forecast_value = float(projected[-1]) if projected else actual
    if method_result["status"] == "insufficient_data" or target is None or forecast_value is None:
        status = "insufficient_data"
    else:
        success = forecast_value >= target if higher_is_better else forecast_value <= target
        if success:
            status = "likely_to_achieve"
        elif actual is not None and (actual >= target if higher_is_better else actual <= target):
            status = "at_risk"
        else:
            status = "unlikely_to_achieve"
    difference = (
        forecast_value - target if forecast_value is not None and target is not None else None
    )
    if difference is not None and "lower" in (current_row.calculation_method or "").casefold():
        difference = -difference
    snapshots = [
        {
            "record_id": str(row.id),
            "indicator_id": selected_id,
            "financial_year": row.financial_year,
            "reporting_period": row.reporting_period,
            "actual": str(row.period_actual) if row.period_actual is not None else None,
            "calculation_state": row.calculation_state,
        }
        for row in selected_rows
    ]
    return {
        "indicator_id": selected_id,
        "indicator_name": current_row.indicator_name,
        "programme": current_row.programme,
        "category": current_row.category,
        "unit_of_measure": current_row.unit_of_measure,
        "calculation_method": current_row.calculation_method,
        "annual_target": str(target) if target is not None else None,
        "current_actual": str(actual) if actual is not None else None,
        "forecast_value": str(forecast_value)
        if forecast_value is not None and method_result["status"] != "insufficient_data"
        else None,
        "achievement_percentage": str(
            (forecast_value / target if higher_is_better else target / forecast_value) * 100
        )
        if forecast_value is not None
        and target not in (None, 0)
        and (higher_is_better or forecast_value != 0)
        else None,
        "shortfall_or_surplus": str(difference) if difference is not None else None,
        "forecast_status": status,
        "method": method_result["method"],
        "method_reason": method_result["reason"],
        "sufficiency": method_result["sufficiency"],
        "data_completeness": (
            f"{len(selected_rows)}/{expected_history_periods} configured periods persisted; "
            f"{len(historical)} valid observations"
        ),
        "data_quality_status": (
            "needs_review"
            if invalid_rows or len(selected_rows) < expected_history_periods
            else "valid"
        ),
        "periods_remaining": len(remaining_codes),
        "historical_points": [
            {
                "period": f"{row.financial_year} {row.reporting_period}",
                "value": str(row.period_actual),
                "kind": "actual",
            }
            for row in historical
        ],
        "forecast_points": [
            {"period": f"{year_label} {code}", "value": str(value), "kind": "forecast"}
            for code, value in zip(remaining_codes, projected, strict=True)
        ],
        "evaluation": method_result["evaluation"],
        "evidence_record_ids": [str(row.id) for row in selected_rows],
        "input_snapshot": snapshots,
        "source_dataset_version_ids": sorted(
            {str(row.source_dataset_version_id) for row in selected_rows}
        ),
    }, selected_rows


def _calendar(db, year_label: str):
    years = db.scalars(select(FinancialYear).where(FinancialYear.enabled.is_(True))).all()
    year_order = {
        year.label: index
        for index, year in enumerate(sorted(years, key=lambda item: item.starts_at))
    }
    year = next((item for item in years if item.label == year_label), None)
    if not year:
        raise HTTPException(
            422,
            detail={
                "code": "FINANCIAL_YEAR_NOT_FOUND",
                "message": "Select a configured financial year.",
            },
        )
    periods = db.scalars(
        select(ReportingPeriod)
        .where(ReportingPeriod.financial_year_id == year.id)
        .order_by(ReportingPeriod.position)
    ).all()
    all_periods = db.execute(
        select(FinancialYear.label, ReportingPeriod.code, ReportingPeriod.position).join(
            ReportingPeriod, ReportingPeriod.financial_year_id == FinancialYear.id
        )
    ).all()
    period_positions = {(label, code): position for label, code, position in all_periods}
    return year, periods, period_positions, year_order


def _persist_result(db, run_id: UUID, item: dict[str, object]) -> ForecastResult:
    result = ForecastResult(
        forecast_run_id=run_id,
        indicator_id=str(item["indicator_id"]),
        indicator_name=item.get("indicator_name"),
        programme=item.get("programme"),
        category=item.get("category"),
        unit_of_measure=item.get("unit_of_measure"),
        calculation_method=item.get("calculation_method"),
        annual_target=item.get("annual_target"),
        current_actual=item.get("current_actual"),
        forecast_value=item.get("forecast_value"),
        achievement_percentage=item.get("achievement_percentage"),
        shortfall_or_surplus=item.get("shortfall_or_surplus"),
        forecast_status=str(item["forecast_status"]),
        method=str(item["method"]),
        method_reason=str(item["method_reason"]),
        sufficiency=str(item["sufficiency"]),
        data_completeness=str(item["data_completeness"]),
        data_quality_status=str(item["data_quality_status"]),
        periods_remaining=int(item["periods_remaining"]),
        historical_points=item["historical_points"],
        forecast_points=item["forecast_points"],
        evidence_record_ids=item["evidence_record_ids"],
        evaluation=item["evaluation"],
    )
    db.add(result)
    return result


def _run_forecasts(
    db,
    actor: Actor,
    request: Request,
    year_label: str,
    through_period: str,
    origin: str,
    programme: str | None = None,
):
    if origin not in {"SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED"}:
        raise HTTPException(
            422,
            detail={"code": "DATA_ORIGIN_INVALID", "message": "Choose a supported data origin."},
        )
    year, periods, positions, year_order = _calendar(db, year_label)
    if through_period not in {period.code for period in periods}:
        raise HTTPException(
            422,
            detail={
                "code": "REPORTING_PERIOD_NOT_FOUND",
                "message": "Choose a period configured for this financial year.",
            },
        )
    all_rows = _rows(actor, db, data_origin=origin)
    if programme:
        selected_name = _programme_label(programme)
        all_rows = [
            row
            for row in all_rows
            if row.programme and selected_name.casefold() in row.programme.casefold()
        ]
    run_ids = {row.ingestion_run_id for row in all_rows}
    ingestion_created = (
        {
            run.id: run.created_at
            for run in db.scalars(
                select(AppIngestionRun).where(AppIngestionRun.id.in_(run_ids))
            ).all()
        }
        if run_ids
        else {}
    )
    analyses = []
    by_indicator: dict[str, list[AppPerformanceRecord]] = {}
    for row in all_rows:
        if row.indicator_id:
            by_indicator.setdefault(row.indicator_id, []).append(row)
    for _indicator_id, records in by_indicator.items():
        item, _selected = _forecast_indicator(
            db, records, ingestion_created, year_label, through_period, positions, year_order
        )
        if item:
            analyses.append(item)
    run = ForecastRun(
        financial_year=year_label,
        reporting_period=through_period,
        data_origin=origin,
        source_dataset_version_ids=sorted(
            {version_id for item in analyses for version_id in item["source_dataset_version_ids"]}
        ),
        input_snapshot=[snapshot for item in analyses for snapshot in item["input_snapshot"]],
        method_version=MODEL_VERSION,
        triggered_by=actor.user.id,
    )
    db.add(run)
    db.flush()
    results = [_persist_result(db, run.id, item) for item in analyses]
    record_event(
        db,
        request,
        "predictive.forecast.generated",
        "success",
        actor_user_id=actor.user.id,
        details={
            "run_id": str(run.id),
            "financial_year": year_label,
            "reporting_period": through_period,
            "data_origin": origin,
            "result_count": len(results),
            "method_version": MODEL_VERSION,
        },
    )
    db.commit()
    return run, results, periods


def _visible_results(actor: Actor, db, run: ForecastRun) -> list[ForecastResult]:
    permitted_ids = {
        str(row.id) for row in _rows(actor, db, data_origin=run.data_origin, deduplicate=False)
    }
    results = db.scalars(
        select(ForecastResult)
        .where(ForecastResult.forecast_run_id == run.id)
        .order_by(ForecastResult.indicator_id)
    ).all()
    return [
        result
        for result in results
        if result.evidence_record_ids and set(result.evidence_record_ids).issubset(permitted_ids)
    ]


def _latest_run(
    actor: Actor,
    db,
    year: str | None = None,
    origin: str | None = None,
    reporting_period: str | None = None,
):
    stmt = select(ForecastRun).order_by(ForecastRun.created_at.desc())
    if year:
        stmt = stmt.where(ForecastRun.financial_year == year)
    if origin:
        stmt = stmt.where(ForecastRun.data_origin == origin)
    if reporting_period:
        stmt = stmt.where(ForecastRun.reporting_period == reporting_period)
    for run in db.scalars(stmt.limit(100)).all():
        if _visible_results(actor, db, run):
            return run
    return None


def _filter_results(
    results: list[ForecastResult],
    *,
    programme: str | None = None,
    indicator_id: str | None = None,
    category: str | None = None,
) -> list[ForecastResult]:
    filtered = results
    if programme:
        term = _programme_label(programme).casefold()
        filtered = [
            item for item in filtered if item.programme and term in item.programme.casefold()
        ]
    if indicator_id:
        filtered = [item for item in filtered if item.indicator_id == indicator_id]
    if category:
        filtered = [item for item in filtered if item.category == category]
    return filtered


@router.get("/options")
def predictive_options(actor: OnboardedActor, db: DbSession):
    _require(actor, "predictive:read")
    origins = []
    available_rows = []
    for origin in ("SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED"):
        rows = _rows(actor, db, data_origin=origin)
        if rows:
            origins.append(origin)
            available_rows.extend(rows)
    years = db.scalars(
        select(FinancialYear)
        .where(FinancialYear.enabled.is_(True))
        .order_by(FinancialYear.position.desc())
    ).all()
    return {
        "financial_years": [
            {
                "label": year.label,
                "starts_at": year.starts_at.isoformat(),
                "ends_at": year.ends_at.isoformat(),
            }
            for year in years
            if any(row.financial_year == year.label for row in available_rows)
        ],
        "origins": origins,
        "programmes": sorted({row.programme for row in available_rows if row.programme}),
        "indicators": sorted({row.indicator_id for row in available_rows if row.indicator_id}),
        "categories": sorted({row.category for row in available_rows if row.category}),
    }


@router.post("/forecasts/run")
def run_forecasts(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    financial_year: str,
    through_period: str,
    data_origin: str,
):
    _require(actor, "predictive:run")
    run, results, _periods = _run_forecasts(
        db, actor, request, financial_year, through_period, data_origin
    )
    return {
        "run_id": str(run.id),
        "financial_year": run.financial_year,
        "reporting_period": run.reporting_period,
        "data_origin": run.data_origin,
        "method_version": run.method_version,
        "generated_at": run.created_at.isoformat(),
        "result_count": len(results),
        "items": [_json_result(item) for item in results],
    }


@router.get("/dashboard")
def dashboard(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    programme: str | None = None,
    indicator_id: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
):
    _require(actor, "predictive:read")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        return {
            "available": False,
            "message": "No forecast run is saved for the selected scope. Generate one after selecting a configured year, period, and data origin.",
            "items": [],
        }
    results = _filter_results(
        _visible_results(actor, db, run),
        programme=programme,
        indicator_id=indicator_id,
        category=category,
    )
    total = len(results)
    page_results = results[(page - 1) * min(page_size, 250) : page * min(page_size, 250)]
    return {
        "available": True,
        "run": {
            "id": str(run.id),
            "financial_year": run.financial_year,
            "reporting_period": run.reporting_period,
            "data_origin": run.data_origin,
            "method_version": run.method_version,
            "generated_at": run.created_at.isoformat(),
        },
        "summary": {
            "total": total,
            "likely_to_achieve": sum(
                item.forecast_status == "likely_to_achieve" for item in results
            ),
            "at_risk": sum(item.forecast_status == "at_risk" for item in results),
            "unlikely_to_achieve": sum(
                item.forecast_status == "unlikely_to_achieve" for item in results
            ),
            "insufficient_data": sum(
                item.forecast_status == "insufficient_data" for item in results
            ),
        },
        "total": total,
        "page": page,
        "page_size": min(page_size, 250),
        "items": [_json_result(item) for item in page_results],
    }


@router.post("/indicators/{indicator_id}/forecast/run")
def run_indicator_forecast(
    indicator_id: str,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    year: str,
    through_period: str,
    data_origin: str,
):
    _require(actor, "predictive:run")
    run, results, _periods = _run_forecasts(db, actor, request, year, through_period, data_origin)
    result = next((item for item in results if item.indicator_id == indicator_id), None)
    if result is None:
        raise HTTPException(
            404,
            detail={
                "code": "INDICATOR_NOT_FOUND",
                "message": "No permitted APP record was found for this indicator and scope.",
            },
        )
    return {"run_id": str(run.id), **_json_result(result)}


@router.get("/indicators/{indicator_id}/forecast")
def get_indicator_forecast(
    indicator_id: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
):
    _require(actor, "predictive:read")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        raise HTTPException(
            404,
            detail={
                "code": "FORECAST_NOT_FOUND",
                "message": "No saved forecast is available for this scope.",
            },
        )
    result = next(
        (item for item in _visible_results(actor, db, run) if item.indicator_id == indicator_id),
        None,
    )
    if not result:
        raise HTTPException(
            404,
            detail={
                "code": "FORECAST_NOT_FOUND",
                "message": "This indicator has no result in the selected run.",
            },
        )
    return {"run_id": str(run.id), "data_origin": run.data_origin, **_json_result(result)}


@router.post("/programmes/{programme_id}/forecast/run")
def run_programme_forecast(
    programme_id: str,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    year: str,
    through_period: str,
    data_origin: str,
):
    _require(actor, "predictive:run")
    run, results, _periods = _run_forecasts(
        db, actor, request, year, through_period, data_origin, programme=programme_id
    )
    return programme_forecast_payload(run, results, programme_id)


def programme_forecast_payload(run: ForecastRun, results: list[ForecastResult], programme: str):
    selected_name = _programme_label(programme)
    selected = [
        item
        for item in results
        if item.programme and selected_name.casefold() in item.programme.casefold()
    ]
    groups: dict[str, list[ForecastResult]] = {}
    for item in selected:
        groups.setdefault(item.unit_of_measure or "Unspecified", []).append(item)
    can_aggregate = len(groups) == 1 and all(
        any(term in (item.calculation_method or "").casefold() for term in ("sum", "additive"))
        for item in selected
    )
    if not can_aggregate:
        return {
            "available": False,
            "reason": "A single programme total is unavailable because valid aggregation requires every included indicator to be additive and measured in the same unit.",
            "items": [_json_result(item) for item in selected],
            "run_id": str(run.id),
        }
    group = next(iter(groups.values()))
    return {
        "available": True,
        "aggregation": "sum of additive indicators with matching unit",
        "unit": group[0].unit_of_measure,
        "current_actual": str(sum(_decimal(item.current_actual) for item in group))
        if all(item.current_actual is not None for item in group)
        else None,
        "forecast_value": str(sum((_decimal(item.forecast_value) or 0) for item in group))
        if all(item.forecast_value is not None for item in group)
        else None,
        "annual_target": str(sum((_decimal(item.annual_target) or 0) for item in group))
        if all(item.annual_target is not None for item in group)
        else None,
        "items": [_json_result(item) for item in selected],
        "run_id": str(run.id),
    }


@router.get("/programmes/{programme_id}/forecast")
def get_programme_forecast(
    programme_id: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
):
    _require(actor, "predictive:read")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        return {"available": False, "reason": "No forecast run is saved for this scope."}
    return programme_forecast_payload(run, _visible_results(actor, db, run), programme_id)


@router.get("/annual-achievement")
def annual_achievement(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    data_origin: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
    reporting_period: str | None = None,
    programme: str | None = None,
    indicator_id: str | None = None,
    category: str | None = None,
):
    _require(actor, "predictive:read")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        return {"available": False, "items": [], "total": 0, "page": page, "page_size": page_size}
    all_results = _filter_results(
        _visible_results(actor, db, run),
        programme=programme,
        indicator_id=indicator_id,
        category=category,
    )
    total = len(all_results)
    results = all_results[(page - 1) * page_size : page * min(page_size, 250)]
    return {
        "available": True,
        "run_id": str(run.id),
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_json_result(item) for item in results],
    }


@router.get("/risks")
def risks(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    data_origin: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    indicator_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
):
    _require(actor, "predictive:read")
    stmt = (
        select(PerformanceRiskAlert)
        .join(ForecastResult, ForecastResult.id == PerformanceRiskAlert.forecast_result_id)
        .join(ForecastRun, ForecastRun.id == ForecastResult.forecast_run_id)
        .order_by(PerformanceRiskAlert.created_at.desc())
    )
    if financial_year:
        stmt = stmt.where(PerformanceRiskAlert.financial_year == financial_year)
    if data_origin:
        stmt = stmt.where(PerformanceRiskAlert.data_origin == data_origin)
    if reporting_period:
        stmt = stmt.where(ForecastRun.reporting_period == reporting_period)
    if programme:
        stmt = stmt.where(ForecastResult.programme.ilike(f"%{_programme_label(programme)}%"))
    if indicator_id:
        stmt = stmt.where(ForecastResult.indicator_id == indicator_id)
    found = []
    for alert in db.scalars(stmt).all():
        source_result = (
            db.get(ForecastResult, alert.forecast_result_id) if alert.forecast_result_id else None
        )
        source_run = db.get(ForecastRun, source_result.forecast_run_id) if source_result else None
        if (
            source_result
            and source_run
            and source_result in _visible_results(actor, db, source_run)
        ):
            found.append(alert)
    found = found[(page - 1) * page_size : page * min(page_size, 250)]
    return {
        "items": [
            {
                "id": str(item.id),
                "indicator_id": item.indicator_id,
                "forecast_result_id": str(item.forecast_result_id)
                if item.forecast_result_id
                else None,
                "programme": item.programme,
                "risk_type": item.risk_type,
                "risk_level": item.risk_level,
                "reason": item.reason,
                "evidence": item.evidence,
                "data_origin": item.data_origin,
                "financial_year": item.financial_year,
                "identified_at": item.created_at.isoformat(),
            }
            for item in found
        ],
        "page": page,
        "page_size": page_size,
    }


@router.post("/risks/detect")
def detect_risks(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    financial_year: str,
    data_origin: str,
    reporting_period: str | None = None,
):
    _require(actor, "predictive:run")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        raise HTTPException(
            409,
            detail={
                "code": "FORECAST_REQUIRED",
                "message": "Generate forecasts before running predictive risk detection.",
            },
        )
    results = _visible_results(actor, db, run)
    alerts = []
    for item in results:
        if item.forecast_status in {"at_risk", "unlikely_to_achieve"}:
            alert = PerformanceRiskAlert(
                forecast_result_id=item.id,
                indicator_id=item.indicator_id,
                programme=item.programme,
                category=item.category,
                risk_type="performance",
                risk_level="moderate" if item.forecast_status == "at_risk" else "high",
                reason=f"Forecast status is {item.forecast_status.replace('_', ' ')}; result is compared with the stored annual target.",
                evidence=[
                    {
                        "current_actual": item.current_actual,
                        "annual_target": item.annual_target,
                        "forecast": item.forecast_value,
                        "method": item.method,
                    }
                ],
                data_origin=run.data_origin,
                financial_year=run.financial_year,
                identified_by=actor.user.id,
            )
            db.add(alert)
            alerts.append(alert)
        if item.forecast_status == "insufficient_data" or item.data_quality_status != "valid":
            alert = PerformanceRiskAlert(
                forecast_result_id=item.id,
                indicator_id=item.indicator_id,
                programme=item.programme,
                risk_type="data_quality",
                risk_level="insufficient_information",
                reason=(
                    "Comparable valid history or target information is insufficient; this is not classified as poor performance."
                    if item.forecast_status == "insufficient_data"
                    else "Source reporting or validation status needs review; this is a data-quality warning, not a performance-risk classification."
                ),
                evidence=[{"data_completeness": item.data_completeness, "method": item.method}],
                data_origin=run.data_origin,
                financial_year=run.financial_year,
                identified_by=actor.user.id,
            )
            db.add(alert)
            alerts.append(alert)
    record_event(
        db,
        request,
        "predictive.risks.detected",
        "success",
        actor_user_id=actor.user.id,
        details={"forecast_run_id": str(run.id), "alerts": len(alerts)},
    )
    db.commit()
    return {
        "forecast_run_id": str(run.id),
        "alerts_created": len(alerts),
        "items": [
            {
                "indicator_id": item.indicator_id,
                "risk_type": item.risk_type,
                "risk_level": item.risk_level,
                "reason": item.reason,
            }
            for item in alerts
        ],
    }


def _scenario_result(
    scenario_type: str,
    value: float | None,
    current: float | None,
    baseline: float | None,
    target: float | None,
    periods_remaining: int,
    *,
    historical_average: float | None = None,
    additive: bool = False,
) -> dict[str, object]:
    if current is None or periods_remaining < 0:
        return {
            "available": False,
            "reason": "Current actual or configured forecast horizon is unavailable.",
        }
    if scenario_type == "continue_trend":
        projected = baseline
        basis = "Saved baseline forecast from the same persisted source records."
    elif scenario_type == "historical_average":
        if historical_average is None:
            return {
                "available": False,
                "reason": "No comparable historical period actuals are available for this scenario.",
            }
        projected = (
            current + historical_average * periods_remaining if additive else historical_average
        )
        basis = "Repeats the arithmetic average of the persisted comparable historical period actuals for the remaining configured periods."
    elif scenario_type == "improvement_per_period":
        if value is None:
            return {
                "available": False,
                "reason": "Enter an improvement assumption percentage per remaining period.",
            }
        if additive:
            baseline_increment = (
                (baseline - current) / periods_remaining
                if baseline is not None and periods_remaining
                else None
            )
            if baseline_increment is None:
                return {
                    "available": False,
                    "reason": "The additive baseline projection is unavailable.",
                }
            projected = current + sum(
                baseline_increment * ((1 + value / 100) ** step)
                for step in range(periods_remaining)
            )
        else:
            projected = (
                baseline * ((1 + value / 100) ** periods_remaining)
                if baseline is not None
                else None
            )
        basis = f"Applies an assumed {value:g}% compounded change per remaining period to the baseline projection."
    else:
        if target is None or periods_remaining == 0:
            return {
                "available": False,
                "reason": "A target and at least one configured period remaining are required to calculate a required rate.",
            }
        rate = (
            (target - current) / periods_remaining
            if additive
            else (target / current) ** (1 / periods_remaining) - 1
            if current > 0 and target >= 0
            else None
        )
        if rate is None:
            return {
                "available": False,
                "reason": "A non-zero positive current actual and non-negative target are required.",
            }
        projected = target
        value = rate if additive else rate * 100
        basis = (
            f"Requires {value:g} additional units per remaining period to reach the target."
            if additive
            else f"Requires an assumed {value:g}% compounded change per remaining period to reach the target."
        )
    return {
        "available": projected is not None,
        "scenario_type": scenario_type,
        "hypothetical": True,
        "baseline_forecast": baseline,
        "scenario_forecast": projected,
        "annual_target": target,
        "difference_from_baseline": projected - baseline
        if projected is not None and baseline is not None
        else None,
        "assumption_value": value,
        "periods_remaining": periods_remaining,
        "explanation": basis,
        "source": "persisted APP forecast result",
    }


def _scenario_payload(scenario: PredictiveScenario):
    return {
        "id": str(scenario.id),
        "title": scenario.title,
        "target_type": scenario.target_type,
        "target_id": scenario.target_id,
        "financial_year": scenario.financial_year,
        "data_origin": scenario.data_origin,
        "scenario_type": scenario.scenario_type,
        "assumptions": scenario.assumptions,
        "result": scenario.result,
        "created_at": scenario.created_at.isoformat(),
        "updated_at": scenario.updated_at.isoformat(),
    }


def _scenario_visible(scenario: PredictiveScenario, actor: Actor, db) -> bool:
    if scenario.owner_id != actor.user.id:
        return False
    if not scenario.source_forecast_run_id:
        return True
    run = db.get(ForecastRun, scenario.source_forecast_run_id)
    if not run:
        return False
    visible = _visible_results(actor, db, run)
    if scenario.target_type == "indicator":
        return any(item.indicator_id == scenario.target_id for item in visible)
    label = _programme_label(scenario.target_id).casefold()
    return any(item.programme and label in item.programme.casefold() for item in visible)


@router.get("/scenarios")
def list_scenarios(
    actor: OnboardedActor,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
):
    _require(actor, "predictive:scenario")
    found = db.scalars(
        select(PredictiveScenario)
        .where(PredictiveScenario.owner_id == actor.user.id)
        .order_by(PredictiveScenario.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(min(page_size, 250))
    ).all()
    found = [item for item in found if _scenario_visible(item, actor, db)]
    return {
        "items": [_scenario_payload(item) for item in found],
        "page": page,
        "page_size": page_size,
    }


@router.post("/scenarios")
def create_scenario(
    body: ScenarioInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "predictive:scenario")
    _calendar(db, body.financial_year)
    scenario = PredictiveScenario(
        owner_id=actor.user.id,
        title=body.title,
        target_type=body.target_type,
        target_id=body.target_id,
        financial_year=body.financial_year,
        data_origin=body.data_origin,
        scenario_type=body.scenario_type,
        assumptions={"value": body.value},
    )
    db.add(scenario)
    db.flush()
    record_event(
        db,
        request,
        "predictive.scenario.created",
        "success",
        actor_user_id=actor.user.id,
        details={
            "scenario_id": str(scenario.id),
            "target_type": body.target_type,
            "data_origin": body.data_origin,
        },
    )
    db.commit()
    return _scenario_payload(scenario)


def _scenario_run(scenario: PredictiveScenario, actor: Actor, db, request: Request):
    if scenario.owner_id != actor.user.id and "users:manage" not in actor.permissions:
        raise HTTPException(
            404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Scenario not found."}
        )
    run = _latest_run(actor, db, scenario.financial_year, scenario.data_origin)
    results = _visible_results(actor, db, run) if run else []
    target_programme = _programme_label(scenario.target_id)
    selected = [
        item
        for item in results
        if (
            item.indicator_id == scenario.target_id
            if scenario.target_type == "indicator"
            else item.programme and target_programme.casefold() in item.programme.casefold()
        )
    ]
    if not selected:
        scenario.result = {
            "available": False,
            "reason": "No saved baseline forecast matches the scenario target.",
        }
        return
    if scenario.target_type == "programme":
        payload = programme_forecast_payload(run, results, scenario.target_id)
        if not payload.get("available"):
            scenario.result = {"available": False, "reason": payload["reason"]}
            return
        current, baseline, target = (
            _decimal(payload.get("current_actual")),
            _decimal(payload.get("forecast_value")),
            _decimal(payload.get("annual_target")),
        )
        remaining = max((item.periods_remaining for item in selected), default=0)
        additive = True
        selected_ids = {item.indicator_id for item in selected}
        averages = []
        for selected_id in selected_ids:
            values = [
                _decimal(snapshot.get("actual"))
                for snapshot in run.input_snapshot
                if snapshot.get("indicator_id") == selected_id
            ]
            valid_values = [value for value in values if value is not None]
            if valid_values:
                averages.append(sum(valid_values) / len(valid_values))
        historical_average = sum(averages) if len(averages) == len(selected_ids) else None
    else:
        item = selected[0]
        current, baseline, target, remaining = (
            _decimal(item.current_actual),
            _decimal(item.forecast_value),
            _decimal(item.annual_target),
            item.periods_remaining,
        )
        additive = any(
            term in (item.calculation_method or "").casefold() for term in ("sum", "additive")
        )
        historical_values = [
            _decimal(snapshot.get("actual"))
            for snapshot in run.input_snapshot
            if snapshot.get("indicator_id") == item.indicator_id
        ]
        valid_values = [value for value in historical_values if value is not None]
        historical_average = sum(valid_values) / len(valid_values) if valid_values else None
    scenario.result = _scenario_result(
        scenario.scenario_type,
        _decimal(scenario.assumptions.get("value")),
        current,
        baseline,
        target,
        remaining,
        historical_average=historical_average,
        additive=additive,
    )
    scenario.source_forecast_run_id = run.id if run else None
    record_event(
        db,
        request,
        "predictive.scenario.run",
        "success",
        actor_user_id=actor.user.id,
        details={"scenario_id": str(scenario.id), "forecast_run_id": str(run.id) if run else None},
    )


@router.get("/scenarios/{scenario_id}")
def get_scenario(scenario_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "predictive:scenario")
    scenario = db.get(PredictiveScenario, scenario_id)
    if not scenario or not _scenario_visible(scenario, actor, db):
        raise HTTPException(
            404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Scenario not found."}
        )
    return _scenario_payload(scenario)


@router.post("/scenarios/{scenario_id}/run")
def run_scenario(
    scenario_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "predictive:scenario")
    scenario = db.get(PredictiveScenario, scenario_id)
    if not scenario:
        raise HTTPException(
            404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Scenario not found."}
        )
    _scenario_run(scenario, actor, db, request)
    db.commit()
    return _scenario_payload(scenario)


@router.delete("/scenarios/{scenario_id}")
def delete_scenario(
    scenario_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
):
    _require(actor, "predictive:scenario")
    scenario = db.get(PredictiveScenario, scenario_id)
    if not scenario or scenario.owner_id != actor.user.id:
        raise HTTPException(
            404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Scenario not found."}
        )
    record_event(
        db,
        request,
        "predictive.scenario.deleted",
        "success",
        actor_user_id=actor.user.id,
        details={"scenario_id": str(scenario.id)},
    )
    db.delete(scenario)
    db.commit()
    return {"deleted": True}


@router.get("/insights")
def list_insights(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    data_origin: str | None = None,
    reporting_period: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
):
    _require(actor, "predictive:read")
    stmt = select(PerformanceInsight).order_by(PerformanceInsight.created_at.desc())
    if financial_year:
        stmt = stmt.where(PerformanceInsight.financial_year == financial_year)
    if data_origin:
        stmt = stmt.where(PerformanceInsight.data_origin == data_origin)
    if reporting_period:
        stmt = stmt.where(PerformanceInsight.reporting_period == reporting_period)
    accessible_record_ids = {
        record_id
        for source_run in db.scalars(select(ForecastRun)).all()
        for result in _visible_results(actor, db, source_run)
        for record_id in result.evidence_record_ids
    }
    found = [
        item
        for item in db.scalars(stmt).all()
        if set(item.source_record_ids).issubset(accessible_record_ids)
    ]
    found = found[(page - 1) * page_size : page * min(page_size, 250)]
    return {
        "items": [
            {
                "id": str(item.id),
                "title": item.title,
                "summary": item.summary,
                "subject_type": item.subject_type,
                "subject_id": item.subject_id,
                "facts": item.facts,
                "interpretation": item.interpretation,
                "consideration": item.consideration,
                "financial_year": item.financial_year,
                "data_origin": item.data_origin,
                "source_record_ids": item.source_record_ids,
                "generated_at": item.created_at.isoformat(),
            }
            for item in found
        ],
        "page": page,
        "page_size": page_size,
    }


@router.post("/insights/generate")
def generate_insights(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    financial_year: str,
    data_origin: str,
    reporting_period: str | None = None,
):
    _require(actor, "predictive:insights")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        raise HTTPException(
            409,
            detail={
                "code": "FORECAST_REQUIRED",
                "message": "Generate forecasts before requesting insights.",
            },
        )
    results = _visible_results(actor, db, run)
    generated = []
    for item in results:
        if item.forecast_status not in {"at_risk", "unlikely_to_achieve"}:
            continue
        insight = PerformanceInsight(
            title=f"Target risk: {item.indicator_name or item.indicator_id}",
            summary=f"The saved forecast classifies this indicator as {item.forecast_status.replace('_', ' ')}.",
            subject_type="indicator",
            subject_id=item.indicator_id,
            facts=[
                {
                    "current_actual": item.current_actual,
                    "annual_target": item.annual_target,
                    "forecast_value": item.forecast_value,
                    "method": item.method,
                    "sufficiency": item.sufficiency,
                }
            ],
            interpretation="This is a data-based projection, not an explanation of why performance changed. The underlying records do not establish causation.",
            consideration="Review the source evidence, reporting completeness and any management context before deciding whether action is needed.",
            financial_year=run.financial_year,
            data_origin=run.data_origin,
            reporting_period=run.reporting_period,
            source_forecast_run_id=run.id,
            source_record_ids=item.evidence_record_ids,
            generated_by=actor.user.id,
        )
        db.add(insight)
        generated.append(insight)
    record_event(
        db,
        request,
        "predictive.insights.generated",
        "success",
        actor_user_id=actor.user.id,
        details={
            "forecast_run_id": str(run.id),
            "count": len(generated),
            "provider": "deterministic",
        },
    )
    db.commit()
    return {
        "provider": "deterministic",
        "ai_provider_configured": False,
        "count": len(generated),
        "items": [
            {
                "id": str(item.id),
                "title": item.title,
                "summary": item.summary,
                "subject_id": item.subject_id,
            }
            for item in generated
        ],
    }


@router.post("/reports/generate")
def generate_report(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    format: str = "xlsx",
    financial_year: str | None = None,
    data_origin: str | None = None,
    reporting_period: str | None = None,
):
    _require(actor, "predictive:export")
    run = _latest_run(actor, db, financial_year, data_origin, reporting_period)
    if not run:
        raise HTTPException(
            409,
            detail={
                "code": "FORECAST_REQUIRED",
                "message": "Generate forecasts before exporting a predictive report.",
            },
        )
    items = sorted(
        _visible_results(actor, db, run),
        key=lambda item: (item.programme or "", item.indicator_id),
    )
    if format not in {"xlsx", "pdf"}:
        raise HTTPException(
            422, detail={"code": "REPORT_FORMAT_INVALID", "message": "Choose xlsx or pdf."}
        )
    result_ids = {item.id for item in items}
    risk_items = (
        db.scalars(
            select(PerformanceRiskAlert)
            .where(PerformanceRiskAlert.forecast_result_id.in_(result_ids))
            .order_by(PerformanceRiskAlert.created_at)
        ).all()
        if result_ids
        else []
    )
    visible_sources = {source_id for item in items for source_id in item.evidence_record_ids}
    insight_items = [
        item
        for item in db.scalars(
            select(PerformanceInsight)
            .where(
                PerformanceInsight.financial_year == run.financial_year,
                PerformanceInsight.data_origin == run.data_origin,
            )
            .order_by(PerformanceInsight.created_at)
        ).all()
        if item.source_record_ids and set(item.source_record_ids).issubset(visible_sources)
    ]
    scenario_items = db.scalars(
        select(PredictiveScenario)
        .where(
            PredictiveScenario.owner_id == actor.user.id,
            PredictiveScenario.source_forecast_run_id == run.id,
        )
        .order_by(PredictiveScenario.created_at)
    ).all()
    facts = [
        [
            "Indicator",
            "Programme",
            "Current actual",
            "Approved annual target",
            "Forecast",
            "Predicted achievement %",
            "Status",
            "Method",
            "Data sufficiency",
            "Data origin",
        ]
    ]
    facts.extend(
        [
            [
                item.indicator_name or item.indicator_id,
                item.programme or "",
                item.current_actual or "Unavailable",
                item.annual_target or "Unavailable",
                item.forecast_value or "Unavailable",
                item.achievement_percentage or "Unavailable",
                item.forecast_status,
                item.method,
                item.sufficiency,
                run.data_origin,
            ]
            for item in items
        ]
    )
    if format == "xlsx":
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Predictive report"
        sheet.append(["Predictive estimate — not an official performance submission"])
        sheet.append(
            [
                f"Financial year {run.financial_year}; through {run.reporting_period}; generated {run.created_at.isoformat()}; model {run.method_version}; origin {run.data_origin}"
            ]
        )
        sheet.append(
            [
                f"Summary: {sum(item.forecast_status == 'likely_to_achieve' for item in items)} likely; "
                f"{sum(item.forecast_status in {'at_risk', 'unlikely_to_achieve'} for item in items)} at risk; "
                f"{sum(item.forecast_status == 'insufficient_data' for item in items)} insufficient data."
            ]
        )
        for row in facts:
            sheet.append([_excel_safe(value) for value in row])
        risk_sheet = workbook.create_sheet("Early warnings")
        risk_sheet.append(
            ["Indicator", "Programme", "Type", "Risk level", "Reason", "Identified at"]
        )
        for risk in risk_items:
            risk_sheet.append(
                [
                    _excel_safe(value)
                    for value in [
                        risk.indicator_id or "Programme",
                        risk.programme or "",
                        risk.risk_type,
                        risk.risk_level,
                        risk.reason,
                        risk.created_at.isoformat(),
                    ]
                ]
            )
        insight_sheet = workbook.create_sheet("Insights")
        insight_sheet.append(
            [
                "Title",
                "Summary",
                "Subject",
                "Interpretation",
                "Management consideration",
                "Data period",
                "Origin",
            ]
        )
        for insight in insight_items:
            insight_sheet.append(
                [
                    _excel_safe(value)
                    for value in [
                        insight.title,
                        insight.summary,
                        f"{insight.subject_type}:{insight.subject_id}",
                        insight.interpretation,
                        insight.consideration,
                        insight.financial_year,
                        insight.data_origin,
                    ]
                ]
            )
        if scenario_items:
            scenario_sheet = workbook.create_sheet("Hypothetical scenarios")
            scenario_sheet.append(
                [
                    "Title",
                    "Target",
                    "Scenario",
                    "Baseline estimate",
                    "Scenario estimate",
                    "Explanation",
                    "Hypothetical",
                ]
            )
            for scenario in scenario_items:
                scenario_sheet.append(
                    [
                        _excel_safe(value)
                        for value in [
                            scenario.title,
                            scenario.target_id,
                            scenario.scenario_type,
                            scenario.result.get("baseline_forecast"),
                            scenario.result.get("scenario_forecast"),
                            scenario.result.get("explanation"),
                            "YES — hypothetical",
                        ]
                    ]
                )
        output = BytesIO()
        workbook.save(output)
        body, media = (
            output.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        suffix = "xlsx"
    else:
        lines = [
            "Predictive estimate — not an official performance submission",
            f"Financial year {run.financial_year}; through {run.reporting_period}; generated {run.created_at.isoformat()}; origin {run.data_origin}",
            f"Summary: {sum(item.forecast_status == 'likely_to_achieve' for item in items)} likely; {sum(item.forecast_status in {'at_risk', 'unlikely_to_achieve'} for item in items)} at risk; {sum(item.forecast_status == 'insufficient_data' for item in items)} insufficient data.",
        ]
        lines.extend(
            f"{item.indicator_id} | actual {item.current_actual or 'unavailable'} | target {item.annual_target or 'unavailable'} | forecast {item.forecast_value or 'unavailable'} | {item.forecast_status} ({item.method}; {item.sufficiency} data sufficiency)"
            for item in items
        )
        lines.extend(
            f"WARNING | {item.indicator_id or 'Programme'} | {item.risk_level} | {item.reason}"
            for item in risk_items
        )
        lines.extend(
            f"INSIGHT | {item.title} | {item.summary} | Consideration: {item.consideration}"
            for item in insight_items
        )
        lines.extend(
            f"HYPOTHETICAL SCENARIO | {item.title} | {item.target_id} | "
            f"baseline {item.result.get('baseline_forecast')} | "
            f"scenario {item.result.get('scenario_forecast')}"
            for item in scenario_items
        )
        body, media, suffix = _pdf_document([lines]), "application/pdf", "pdf"
    record_event(
        db,
        request,
        "predictive.report.exported",
        "success",
        actor_user_id=actor.user.id,
        details={"forecast_run_id": str(run.id), "format": suffix, "data_origin": run.data_origin},
    )
    db.commit()
    return Response(
        body,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="predictive-report-{run.financial_year}.{suffix}"'
        },
    )
