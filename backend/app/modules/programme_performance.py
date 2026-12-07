"""Programme and Programme 3 category views over persisted Phase 4 APP records."""

from collections import defaultdict
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from openpyxl import Workbook
from sqlalchemy import select

from app.api.dependencies import DbSession, OnboardedActor
from app.modules.performance.intelligence_api import _rows, _rules
from app.modules.performance.models import AppPerformanceRecord
from app.modules.performance.services.intelligence import PROGRAMMES, aggregate, row_view
from app.modules.performance.services.report_exports import _pdf_document
from app.services.audit import record_event

router = APIRouter(prefix="/programmes", tags=["Strategic Programme Performance"])


def _programme_name(number: int) -> str:
    if number not in range(1, 5):
        from fastapi import HTTPException

        raise HTTPException(
            404, detail={"code": "PROGRAMME_NOT_FOUND", "message": "Unknown strategic programme."}
        )
    return PROGRAMMES[number - 1]


def _matches_programme(value: str | None, number: int) -> bool:
    if not value:
        return False
    text = value.casefold()
    aliases = (
        ("administration",),
        ("research", "skills planning"),
        ("occupationally directed",),
        ("education and training quality assurance", "etqa"),
    )[number - 1]
    return any(alias in text for alias in aliases)


def _programme_rows(
    actor,
    db,
    number: int,
    *,
    financial_year=None,
    reporting_period=None,
    data_origin=None,
    dataset_version_id=None,
):
    _programme_name(number)
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        version_id=dataset_version_id,
    )
    return [row for row in rows if _matches_programme(row.programme, number)]


def _view(rows, rules, *, category=None, status=None, search=None):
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
    return items


def _category_summaries(rows, rules):
    groups = defaultdict(list)
    for row in rows:
        groups[row.category or "Unspecified"].append(row)
    results = []
    for name, items in sorted(groups.items(), key=lambda pair: pair[0].casefold()):
        summary = aggregate(items, rules)
        results.append(
            {
                "name": name,
                "description": None,
                "total_indicators": summary["total_indicators"],
                "valid_reported": summary["valid_reported"],
                "meeting_target": summary["meeting_target"],
                "below_target": summary["below_target"],
                "attention_count": len(summary["attention"]),
                "distribution": summary["distribution"],
                "target_actual_by_unit": summary["target_actual_by_unit"],
                "readiness": summary["readiness"],
            }
        )
    return results


@router.get("")
def programmes(actor: OnboardedActor, db: DbSession, data_origin: str | None = None):
    rows = []
    for origin in (data_origin,) if data_origin else ("SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED"):
        for number in range(1, 5):
            rows.extend(_programme_rows(actor, db, number, data_origin=origin))
    names = sorted({row.programme for row in rows if row.programme})
    return [
        {
            "id": number,
            "name": name,
            "available": any(_matches_programme(source, number) for source in names),
        }
        for number, name in enumerate(PROGRAMMES, start=1)
    ]


@router.get("/{programme_id}")
def programme_detail(programme_id: int, actor: OnboardedActor, db: DbSession):
    return {
        "id": programme_id,
        "name": _programme_name(programme_id),
        "description": None,
        "objectives": [],
        "description_status": "No approved programme description is stored with the APP records.",
    }


@router.get("/{programme_id}/overview")
def programme_overview(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    ruleset, rules = _rules(db)
    records = _view(rows, rules, category=category, status=status, search=search)
    # Keep aggregation on the same Phase 5 service; filters select the source rows first.
    matching_rows = [row for row in rows if (not category or row.category == category)]
    if status or search:
        ids = {item["id"] for item in records}
        matching_rows = [row for row in matching_rows if str(row.id) in ids]
    data = aggregate(matching_rows, rules)
    run_ids = {row.ingestion_run_id for row in rows}
    timestamps = []
    if run_ids:
        from app.modules.performance.models import AppIngestionRun

        timestamps = db.scalars(
            select(AppIngestionRun.created_at).where(AppIngestionRun.id.in_(run_ids))
        ).all()
    data.update(
        {
            "programme_id": programme_id,
            "programme": _programme_name(programme_id),
            "description": None,
            "objectives": [],
            "description_status": (
                "Approved programme description and objectives are not stored "
                "in the current APP schema."
            ),
            "last_updated_at": max(timestamps).isoformat() if timestamps else None,
            "dataset_version_ids": sorted({str(row.source_dataset_version_id) for row in rows}),
            "rule_set_version": ruleset.version if ruleset else None,
            "categories": _category_summaries(matching_rows, rules) if programme_id == 3 else [],
            "records": records,
        }
    )
    record_event(
        db,
        request,
        "programme.performance.viewed",
        "success",
        actor_user_id=actor.user.id,
        details={
            "programme_id": programme_id,
            "dataset_version_id": str(dataset_version_id) if dataset_version_id else None,
            "data_origin": data_origin,
        },
    )
    db.commit()
    return data


@router.get("/{programme_id}/kpis")
def programme_kpis(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    if category:
        rows = [row for row in rows if row.category == category]
    _, rules = _rules(db)
    filtered_ids = {
        item["id"] for item in _view(rows, rules, category=category, status=status, search=search)
    }
    rows = [row for row in rows if str(row.id) in filtered_ids]
    data = aggregate(rows, rules)
    return {
        key: data[key]
        for key in (
            "total_indicators",
            "valid_reported",
            "meeting_target",
            "below_target",
            "ahead_of_schedule",
            "data_quality_concerns",
            "readiness",
            "distribution",
        )
    }


@router.get("/{programme_id}/distribution")
def programme_distribution(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
):
    return programme_kpis(
        programme_id,
        actor,
        db,
        financial_year,
        reporting_period,
        data_origin,
        dataset_version_id,
        category,
    )["distribution"]


@router.get("/{programme_id}/categories")
def programme_categories(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    _, rules = _rules(db)
    return _category_summaries(rows, rules)


@router.get("/{programme_id}/trends")
def programme_trends(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    if category:
        rows = [row for row in rows if row.category == category]
    groups = defaultdict(list)
    for row in rows:
        if row.indicator_id and row.calculated_achievement_percentage is not None:
            groups[(row.indicator_id, row.unit_of_measure, row.calculation_method)].append(row)
    series = []
    for (indicator_id, unit, method), points in groups.items():
        if len({point.reporting_period for point in points}) < 2:
            continue
        series.append(
            {
                "indicator_id": indicator_id,
                "indicator": points[0].indicator_name,
                "unit": unit,
                "methodology": method,
                "values": [
                    {
                        "period": (
                            f"{row.financial_year or 'Year unavailable'} · "
                            f"{row.reporting_period or 'Period unavailable'}"
                        ),
                        "achievement": str(row.calculated_achievement_percentage),
                    }
                    for row in sorted(points, key=lambda item: item.reporting_period or "")
                ],
            }
        )
    return {
        "series": series,
        "note": "Only persisted periods for the same indicator, unit and methodology are compared.",
    }


@router.get("/{programme_id}/attention")
def programme_attention(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    if category:
        rows = [row for row in rows if row.category == category]
    _, rules = _rules(db)
    return aggregate(rows, rules)["attention"]


@router.get("/{programme_id}/indicators")
def programme_indicators(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=250),
    sort: str = "indicator_id",
    direction: str = "asc",
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    _, rules = _rules(db)
    items = _view(rows, rules, category=category, status=status, search=search)
    allowed = {
        "indicator_id",
        "indicator",
        "category",
        "achievement_percentage",
        "period_actual",
        "performance_status",
    }
    if sort in allowed:
        items.sort(key=lambda item: str(item.get(sort) or ""), reverse=direction.lower() == "desc")
    offset = (page - 1) * page_size
    return {
        "items": items[offset : offset + page_size],
        "total": len(items),
        "page": page,
        "page_size": page_size,
        "data_origin": next(iter({item["data_origin"] for item in items}), data_origin),
    }


@router.get("/{programme_id}/categories/{category_name}/overview")
def category_overview(
    programme_id: int,
    category_name: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    category = next(
        (
            item
            for item in _category_summaries(rows, _rules(db)[1])
            if item["name"].casefold() == category_name.casefold()
        ),
        None,
    )
    if not category:
        from fastapi import HTTPException

        raise HTTPException(
            404,
            detail={
                "code": "CATEGORY_NOT_FOUND",
                "message": "This category is not present in the selected APP records.",
            },
        )
    return category


@router.get("/{programme_id}/categories/{category_name}")
def category_detail(
    programme_id: int,
    category_name: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    return category_overview(
        programme_id,
        category_name,
        actor,
        db,
        financial_year,
        reporting_period,
        data_origin,
        dataset_version_id,
    )


@router.get("/{programme_id}/categories/{category_name}/indicators")
def category_indicators(
    programme_id: int,
    category_name: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    status: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=250),
):
    return programme_indicators(
        programme_id,
        actor,
        db,
        financial_year,
        reporting_period,
        data_origin,
        dataset_version_id,
        category_name,
        status,
        search,
        page,
        page_size,
    )


@router.get("/{programme_id}/categories/{category_name}/trends")
def category_trends(
    programme_id: int,
    category_name: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    return programme_trends(
        programme_id,
        actor,
        db,
        financial_year,
        data_origin,
        dataset_version_id,
        category_name,
    )


def _export(
    programme_id: int,
    rows: list[AppPerformanceRecord],
    rules: list[object],
    fmt: str,
    category: str | None,
):
    name = _programme_name(programme_id)
    data = aggregate(rows, rules)
    items = _view(rows, rules, category=category)
    synthetic = data["data_origin"] == "SYNTHETIC"
    disclaimer = "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY" if synthetic else ""
    if fmt == "pdf":
        lines = [
            "CHIETA DATA LAB",
            f"Programme {programme_id}: {name}",
            f"Category: {category or 'All'}",
            f"Data origin: {data['data_origin']}",
            f"Generated: {datetime.now(UTC).isoformat()}",
            disclaimer,
            (
                f"Indicators: {data['total_indicators']} | Valid: {data['valid_reported']} "
                f"| Below target: {data['below_target']}"
            ),
            "Indicator | Category | Unit | Target | Actual | Variance | Status",
        ]
        lines.extend(
            (
                f"{item['indicator_id']} | {item['category']} | {item['unit']} "
                f"| {item['period_target']} | {item['period_actual']} | {item['variance']} "
                f"| {item['classification_label']}"
            )
            for item in items[:35]
        )
        return _pdf_document([lines]), "application/pdf", "pdf"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Programme scorecard"
    sheet.append(
        [
            "CHIETA DATA LAB",
            name,
            "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY"
            if synthetic
            else data["data_origin"],
        ]
    )
    sheet.append(
        [
            "Indicator ID",
            "Indicator",
            "Category",
            "Unit",
            "Baseline",
            "Annual target",
            "Period target",
            "Period actual",
            "Cumulative target",
            "Cumulative actual",
            "Variance",
            "Achievement %",
            "Classification",
            "Data quality",
        ]
    )
    for item in items:
        sheet.append(
            [
                item.get("indicator_id"),
                item.get("indicator"),
                item.get("category"),
                item.get("unit"),
                item.get("baseline"),
                item.get("annual_target"),
                item.get("period_target"),
                item.get("period_actual"),
                item.get("cumulative_target"),
                item.get("cumulative_actual"),
                item.get("variance"),
                item.get("achievement_percentage"),
                item.get("classification_label"),
                item.get("data_quality_status"),
            ]
        )
    summary = workbook.create_sheet("Summary")
    summary.append(["Metric", "Value"])
    for label, key in (
        ("Total indicators", "total_indicators"),
        ("Valid reported", "valid_reported"),
        ("Meeting target", "meeting_target"),
        ("Below target", "below_target"),
        ("Ahead of target", "ahead_of_schedule"),
        ("Reporting readiness", "readiness"),
    ):
        summary.append([label, data[key]])
    buffer = BytesIO()
    workbook.save(buffer)
    return (
        buffer.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xlsx",
    )


@router.get("/{programme_id}/export")
def programme_export(
    programme_id: int,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    format: str = "xlsx",
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
):
    if "app.validation.export" not in actor.permissions:
        from fastapi import HTTPException

        raise HTTPException(
            403,
            detail={"code": "PERMISSION_DENIED", "message": "You cannot export programme reports."},
        )
    if format not in {"xlsx", "pdf"}:
        from fastapi import HTTPException

        raise HTTPException(
            422, detail={"code": "INVALID_FORMAT", "message": "Choose xlsx or pdf."}
        )
    rows = _programme_rows(
        actor,
        db,
        programme_id,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        dataset_version_id=dataset_version_id,
    )
    if category:
        rows = [row for row in rows if row.category == category]
    _, rules = _rules(db)
    filtered_ids = {
        item["id"] for item in _view(rows, rules, category=category, status=status, search=search)
    }
    rows = [row for row in rows if str(row.id) in filtered_ids]
    payload, mime, ext = _export(programme_id, rows, rules, format, category)
    record_event(
        db,
        request,
        "programme.performance.exported",
        "success",
        actor_user_id=actor.user.id,
        details={
            "programme_id": programme_id,
            "category": category,
            "format": ext,
            "records": len(rows),
        },
    )
    db.commit()
    return Response(
        payload,
        media_type=mime,
        headers={
            "Content-Disposition": f"attachment; filename=chieta-programme-{programme_id}.{ext}"
        },
    )


@router.get("/{programme_id}/categories/{category_name}/export")
def category_export(
    programme_id: int,
    category_name: str,
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    format: str = "xlsx",
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    status: str | None = None,
    search: str | None = None,
):
    return programme_export(
        programme_id,
        actor,
        db,
        request,
        format,
        financial_year,
        reporting_period,
        data_origin,
        dataset_version_id,
        category_name,
        status,
        search,
    )
