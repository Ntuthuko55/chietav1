"""Advanced monitoring views over the same authorized APP records as Phase 5."""

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from openpyxl import Workbook
from sqlalchemy import select

from app.api.dependencies import DbSession, OnboardedActor
from app.modules.catalogue.models import DatasetVersion
from app.modules.performance.intelligence_api import _excel_text, _rows, _rules
from app.modules.performance.models import (
    AppIngestionRun,
    AppSourceEvidence,
    AppValidationFinding,
    AppValidationRun,
    PerformanceClassificationHistory,
)
from app.modules.performance.services.intelligence import aggregate, row_view
from app.modules.performance.services.report_exports import _pdf_document
from app.services.audit import record_event

router = APIRouter(prefix="/performance/analytics", tags=["Advanced Performance Analytics"])
KINDS = {
    "quarterly",
    "six-monthly",
    "annual-progress",
    "ahead-of-schedule",
    "upcoming-readiness",
    "variance",
    "high-achievement",
}


def _data(
    actor,
    db,
    *,
    financial_year=None,
    reporting_period=None,
    programme=None,
    category=None,
    status=None,
    data_origin=None,
    dataset_version_id=None,
    search=None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        programme=programme,
        data_origin=data_origin,
        version_id=dataset_version_id,
    )
    ruleset, rules = _rules(db)
    items = [row_view(row, rules) for row in rows]
    if category:
        items = [item for item in items if item["category"] == category]
    if status:
        items = [item for item in items if item["performance_status"] == status]
    if search:
        term = search.casefold()
        items = [
            item
            for item in items
            if term in str(item["indicator_id"] or "").casefold()
            or term in str(item["indicator"] or "").casefold()
        ]
    by_id = {item["id"]: item for item in items}
    filtered = [row for row in rows if str(row.id) in by_id]
    return filtered, [by_id[str(row.id)] for row in filtered], ruleset, rules


def _quarter(value):
    normalized = (value or "").strip().upper().replace(" ", "")
    return normalized if normalized in {"Q1", "Q2", "Q3", "Q4"} else None


def _favorable_change(first, second, method):
    if first is None or second is None or first == second:
        return "unchanged" if first == second and first is not None else "insufficient data"
    higher_better = "lower" not in (method or "").casefold()
    improved = second > first if higher_better else second < first
    return "improved" if improved else "declined"


def _quarter_comparison(rows, items, first_period=None, second_period=None):
    item_by_id = {item["id"]: item for item in items}
    groups = defaultdict(dict)
    for row in rows:
        quarter = _quarter(row.reporting_period)
        if quarter:
            groups[row.indicator_id][quarter] = row
    result = []
    improving = declining = 0
    for indicator_id, records in groups.items():
        exemplar = next(iter(records.values()))
        qvalues = {}
        for q in ("Q1", "Q2", "Q3", "Q4"):
            row = records.get(q)
            qvalues[q] = {
                "target": str(row.period_target) if row and row.period_target is not None else None,
                "actual": str(row.period_actual) if row and row.period_actual is not None else None,
                "achievement": str(row.calculated_achievement_percentage)
                if row and row.calculated_achievement_percentage is not None
                else None,
                "classification": item_by_id[str(row.id)]["classification_label"]
                if row and str(row.id) in item_by_id
                else None,
            }
        first = records.get(first_period) if first_period else None
        second = records.get(second_period) if second_period else None
        eligible = bool(
            first
            and second
            and first.unit_of_measure == second.unit_of_measure
            and first.calculation_method == second.calculation_method
        )
        change = (
            _favorable_change(
                first.calculated_achievement_percentage,
                second.calculated_achievement_percentage,
                exemplar.calculation_method,
            )
            if eligible
            else "incomparable"
            if first and second
            else "insufficient data"
        )
        improving += change == "improved"
        declining += change == "declined"
        latest = records[sorted(records, key=lambda q: int(q[1:]))[-1]]
        latest_item = item_by_id.get(str(latest.id), {})
        result.append(
            {
                "indicator_id": indicator_id,
                "indicator": exemplar.indicator_name,
                "programme": exemplar.programme,
                "category": exemplar.category,
                "unit": exemplar.unit_of_measure,
                "quarters": qvalues,
                "variance": latest_item.get("variance"),
                "classification": latest_item.get("classification_label"),
                "trend": change if first_period and second_period else "not compared",
                "methodology": exemplar.calculation_method,
            }
        )
    return result, improving, declining


def _annual_progress(rows, items):
    item_by_id = {item["id"]: item for item in items}
    result = []
    for row in rows:
        item = item_by_id.get(str(row.id))
        if not item:
            continue
        method = (row.calculation_method or "").casefold()
        annual_target = row.annual_target
        actual = row.cumulative_actual
        eligible = method in {"sum", "additive"}
        progress = (
            actual / annual_target * Decimal(100)
            if eligible and actual is not None and annual_target not in (None, 0)
            else None
        )
        result.append(
            {
                **item,
                "annual_achievement_percentage": str(progress) if progress is not None else None,
                "annual_progress_state": "comparable"
                if progress is not None
                else "unavailable: cumulative target or additive methodology is missing",
            }
        )
    return result


def _select_kind(kind, rows, items, first_period=None, second_period=None):
    if kind == "quarterly":
        table, improved, declined = _quarter_comparison(rows, items, first_period, second_period)
        metric_rows = [r for r in rows if _quarter(r.reporting_period)]
        metric_items = [item for item in items if _quarter(item.get("reporting_period"))]
        values = [item for item in metric_items if item.get("calculation_state") == "valid"]
        first_set = {r.indicator_id: r for r in rows if r.reporting_period == first_period}
        second_set = {r.indicator_id: r for r in rows if r.reporting_period == second_period}
        changes = []
        for key, first in first_set.items():
            second = second_set.get(key)
            if second is None:
                continue
            if (
                first.unit_of_measure != second.unit_of_measure
                or first.calculation_method != second.calculation_method
            ):
                changes.append("incomparable")
            else:
                changes.append(
                    _favorable_change(
                        first.calculated_achievement_percentage,
                        second.calculated_achievement_percentage,
                        first.calculation_method,
                    )
                )
        return table, {
            "reported": len(values),
            "meeting_target": sum(item.get("performance_status") == "achieved" for item in values),
            "below_target": sum(
                item.get("performance_status") in {"below-target", "nil-achievement"}
                for item in values
            ),
            "improving": changes.count("improved"),
            "declining": changes.count("declined"),
            "missing": sum(r.calculation_state in {"missing", "invalid"} for r in metric_rows),
            "comparison_note": (
                "Achievement is compared only for the same indicator and selected persisted "
                "quarters. Direction uses stored calculation-method hints; no all-indicator "
                "average is calculated."
            ),
        }
    if kind == "six-monthly":
        six = [
            r
            for r in rows
            if any(x in (r.reporting_period or "").casefold() for x in ("six", "half", "h1", "h2"))
        ]
        selected = {str(r.id): item for r, item in zip(rows, items, strict=True) if r in six}
        return [selected[str(r.id)] for r in six if str(r.id) in selected], {
            "available_periods": sorted({r.reporting_period for r in six if r.reporting_period}),
            "note": (
                "Only persisted six-month or half-year periods are shown; quarterly values "
                "are not silently combined."
            ),
        }
    if kind == "annual-progress":
        result = _annual_progress(rows, items)
        return result, {
            "comparable": sum(x["annual_progress_state"] == "comparable" for x in result),
            "note": (
                "Annual progress is calculated only for additive methods with stored "
                "cumulative actual and non-zero annual target. No cumulative target is stored."
            ),
        }
    if kind == "ahead-of-schedule":
        selected = [
            item
            for item in items
            if item["performance_status"] == "achieved"
            and item["achievement_percentage"] is not None
        ]
        return selected, {
            "count": len(selected),
            "definition": "Phase 5 achieved classification for the current persisted period.",
            "note": (
                "A cumulative target schedule is not stored. This means above current "
                "period target, not a forecast."
            ),
        }
    if kind == "upcoming-readiness":
        selected = []
        for row, item in zip(rows, items, strict=True):
            annual = row.annual_target
            actual = row.cumulative_actual
            additive = (row.calculation_method or "").casefold() in {"sum", "additive"}
            state = (
                "not due"
                if row.calculation_state == "not_due"
                else (
                    "reported below annual target"
                    if additive and annual is not None and actual is not None and actual < annual
                    else "missing or schedule unavailable"
                    if not additive or actual is None or annual is None
                    else "annual target currently met"
                )
            )
            selected.append({**item, "readiness_proxy": state})
        return selected, {
            "note": (
                "This is a reporting/annual-progress proxy. The schema has no upcoming "
                "target schedule or due-date registry."
            ),
        }
    if kind == "variance":
        selected = sorted(
            (item for item in items if item["variance"] is not None),
            key=lambda item: abs(Decimal(item["variance"])),
            reverse=True,
        )
        return selected, {
            "count": len(selected),
            "note": "Variance is actual minus period target from the stored Phase 4 calculation.",
        }
    selected = [item for item in items if item["performance_status"] == "achieved"]
    return selected, {
        "count": len(selected),
        "definition": "The active Phase 5 achieved classification; no new threshold is introduced.",
    }


@router.get("/options")
def analytics_options(actor: OnboardedActor, db: DbSession):
    records = _rows(
        actor,
        db,
        data_origins=("SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED"),
        deduplicate=False,
        require_single_origin=False,
    )
    versions = (
        db.scalars(
            select(DatasetVersion).where(
                DatasetVersion.id.in_({r.source_dataset_version_id for r in records})
            )
        ).all()
        if records
        else []
    )
    return {
        "financial_years": sorted(
            {r.financial_year for r in records if r.financial_year}, reverse=True
        ),
        "periods": sorted({r.reporting_period for r in records if r.reporting_period}),
        "programmes": sorted({r.programme for r in records if r.programme}),
        "categories": sorted({r.category for r in records if r.category}),
        "origins": sorted({r.data_origin for r in records}),
        "versions": [
            {"id": str(v.id), "label": f"v{v.version_number} · {v.original_filename}"}
            for v in versions
        ],
        "owners": [],
    }


@router.get("/{kind}")
def analytics(
    kind: str,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    category: str | None = None,
    indicator_id: str | None = None,
    search: str | None = None,
    status: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    first_period: str | None = None,
    second_period: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=250),
    sort: str = "indicator_id",
    direction: str = "asc",
):
    if kind not in KINDS:
        from fastapi import HTTPException

        raise HTTPException(
            404, detail={"code": "ANALYTIC_NOT_FOUND", "message": "Unknown analytical view."}
        )
    rows, items, _ruleset, _rules_list = _data(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        programme=programme,
        category=category,
        status=status,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
        search=search or indicator_id,
    )
    data_distribution = aggregate(rows, _ruleset)["distribution"]
    data, metrics = _select_kind(kind, rows, items, first_period, second_period)
    if sort in {
        "indicator_id",
        "indicator",
        "programme",
        "category",
        "variance",
        "achievement_percentage",
    }:
        data.sort(
            key=lambda item: str(item.get(sort) or "").casefold(),
            reverse=direction.casefold() == "desc",
        )
    if kind == "quarterly":
        total = len(data)
        data = data[(page - 1) * page_size : page * page_size]
    else:
        total = len(data)
        data = data[(page - 1) * page_size : page * page_size]
    if request.method == "GET":
        record_event(
            db,
            request,
            "performance.analytics.viewed",
            "success",
            actor_user_id=actor.user.id,
            details={
                "kind": kind,
                "financial_year": financial_year,
                "reporting_period": reporting_period,
                "dataset_version_id": str(dataset_version_id) if dataset_version_id else None,
            },
        )
        db.commit()
    return {
        "kind": kind,
        "data_origin": next(iter({r.data_origin for r in rows}), data_origin or "UNCLASSIFIED"),
        "financial_year": financial_year,
        "reporting_period": reporting_period,
        "total": total,
        "page": page,
        "page_size": page_size,
        "metrics": metrics,
        "distribution": data_distribution,
        "items": data,
    }


@router.get("/indicators/{indicator_id}")
def indicator_analysis(
    indicator_id: str,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        data_origin=data_origin,
        version_id=dataset_version_id,
    )
    matches = [r for r in rows if r.indicator_id == indicator_id]
    if not matches:
        from fastapi import HTTPException

        raise HTTPException(
            404,
            detail={
                "code": "INDICATOR_NOT_FOUND",
                "message": "Indicator not found in the selected authorised data.",
            },
        )
    ruleset, rules = _rules(db)
    order = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "SIX_MONTHLY": 5, "ANNUAL": 6}
    matches.sort(
        key=lambda r: (
            r.financial_year or "",
            order.get((r.reporting_period or "").upper(), 99),
        )
    )
    items = [row_view(r, rules) for r in matches]
    record_ids = [r.id for r in matches]
    evidence = db.scalars(
        select(AppSourceEvidence).where(AppSourceEvidence.performance_record_id.in_(record_ids))
    ).all()
    findings = db.scalars(
        select(AppValidationFinding)
        .join(AppValidationRun, AppValidationRun.id == AppValidationFinding.validation_run_id)
        .join(AppIngestionRun, AppIngestionRun.id == AppValidationRun.ingestion_run_id)
        .where(
            AppIngestionRun.id.in_({r.ingestion_run_id for r in matches}),
            AppValidationFinding.indicator_id == indicator_id,
        )
    ).all()
    history = db.scalars(
        select(PerformanceClassificationHistory)
        .where(PerformanceClassificationHistory.performance_record_id.in_(record_ids))
        .order_by(PerformanceClassificationHistory.classified_at.desc())
    ).all()
    numeric = [r for r in matches if r.calculated_achievement_percentage is not None]
    observations = []
    if items[-1]["performance_status"] in {"below-target", "nil-achievement"}:
        observations.append(
            "Actual performance is below the configured current-period target classification."
        )
    if len(numeric) >= 2:
        previous, current = numeric[-2], numeric[-1]
        if (
            current.unit_of_measure == previous.unit_of_measure
            and current.calculation_method == previous.calculation_method
        ):
            delta = (
                current.calculated_achievement_percentage
                - previous.calculated_achievement_percentage
            )
            observations.append(
                f"Achievement changed by {delta}% between the last two comparable records."
            )
        else:
            observations.append(
                "The last two records use different units or methods and are not compared."
            )
    else:
        observations.append("There is not enough persisted comparable history to describe a trend.")
    by_version = {str(r.id): str(r.source_dataset_version_id) for r in matches}
    record_event(
        db,
        request,
        "performance.indicator.analysis.viewed",
        "success",
        actor_user_id=actor.user.id,
        details={"indicator_id": indicator_id, "record_count": len(matches)},
    )
    db.commit()
    return {
        "indicator_id": indicator_id,
        "records": items,
        "rule_set_version": ruleset.version if ruleset else None,
        "evidence": [
            {
                "filename": e.original_filename,
                "worksheet": e.worksheet_name,
                "cell": e.cell_address,
                "field": e.field_name,
                "row": e.row_number,
                "dataset_version_id": str(e.dataset_version_id),
            }
            for e in evidence
        ]
        if "app.evidence.read" in actor.permissions
        else [],
        "findings": [
            {
                "severity": f.severity,
                "status": f.status,
                "description": f.description,
                "recommended_action": f.recommended_action,
            }
            for f in findings
        ],
        "history": [
            {
                "financial_year": h.financial_year,
                "reporting_period": h.reporting_period,
                "classification": h.classification,
                "explanation": h.explanation,
                "classified_at": h.classified_at.isoformat(),
            }
            for h in history
        ],
        "insights": observations,
        "dataset_versions": sorted(set(by_version.values())),
        "readiness": aggregate(matches, rules)["readiness"],
    }


@router.get("/{kind}/export")
def analytics_export(
    kind: str,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    category: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    search: str | None = None,
    status: str | None = None,
    first_period: str | None = None,
    second_period: str | None = None,
    format: str = "xlsx",
):
    if kind not in KINDS or format not in {"xlsx", "pdf"}:
        from fastapi import HTTPException

        raise HTTPException(
            422,
            detail={
                "code": "INVALID_EXPORT",
                "message": "Choose a supported analytic and xlsx or pdf.",
            },
        )
    if "app.validation.export" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You cannot export analytical reports.",
            },
        )
    rows, items, _, rules = _data(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        programme=programme,
        category=category,
        search=search,
        status=status,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    data, metrics = _select_kind(kind, rows, items, first_period, second_period)
    synthetic = bool(rows) and all(row.data_origin == "SYNTHETIC" for row in rows)
    if format == "pdf":
        lines = [
            "CHIETA DATA LAB",
            f"Advanced performance report: {kind}",
            f"Financial year: {financial_year or 'All available'}",
            f"Reporting period: {reporting_period or 'All available'}",
            f"Data origin: {rows[0].data_origin if rows else data_origin or 'UNCLASSIFIED'}",
            "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY" if synthetic else "",
            f"Generated: {datetime.now(UTC).isoformat()}",
            f"Metrics: {metrics}",
        ]
        lines.extend(
            (
                f"{item.get('indicator_id')} | {item.get('indicator')} | "
                f"{item.get('classification_label', item.get('classification'))} | "
                f"{item.get('variance')}"
            )
            for item in data[:40]
        )
        payload, mime, ext = _pdf_document([lines]), "application/pdf", "pdf"
    else:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = kind[:31]
        sheet.append(
            [
                _excel_text("CHIETA DATA LAB"),
                _excel_text(kind),
                _excel_text(
                    "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY"
                    if synthetic
                    else (rows[0].data_origin if rows else "UNCLASSIFIED")
                ),
            ]
        )
        sheet.append(
            [
                "Indicator ID",
                "Indicator",
                "Programme",
                "Category",
                "Period",
                "Target",
                "Actual",
                "Variance",
                "Achievement",
                "Classification",
                "Trend / state",
            ]
        )
        for item in data:
            sheet.append(
                [
                    _excel_text(item.get("indicator_id")),
                    _excel_text(item.get("indicator")),
                    _excel_text(item.get("programme")),
                    _excel_text(item.get("category")),
                    _excel_text(item.get("reporting_period")),
                    item.get("period_target"),
                    item.get("period_actual"),
                    item.get("variance"),
                    item.get("achievement_percentage"),
                    _excel_text(item.get("classification_label", item.get("classification"))),
                    _excel_text(
                        item.get(
                            "trend", item.get("readiness_proxy", item.get("annual_progress_state"))
                        )
                    ),
                ]
            )
        summary = workbook.create_sheet("Definitions")
        summary.append(["Metric", "Value"])
        for key, value in metrics.items():
            summary.append([key, str(value)])
        buf = BytesIO()
        workbook.save(buf)
        payload, mime, ext = (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xlsx",
        )
    record_event(
        db,
        request,
        "performance.analytics.exported",
        "success",
        actor_user_id=actor.user.id,
        details={"kind": kind, "format": ext, "rows": len(data)},
    )
    db.commit()
    return Response(
        payload,
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename=chieta-{kind}.{ext}"},
    )
