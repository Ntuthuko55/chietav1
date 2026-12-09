"""Phase 5 overview, scorecard and four-robot rule APIs."""

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from openpyxl import Workbook
from sqlalchemy import and_, false, or_, select, true

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import Role, User, UserRole
from app.modules.catalogue.models import (
    DataOwnerAssignment,
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetVersion,
)
from app.modules.performance.models import (
    AppIngestionRun,
    AppPerformanceRecord,
    AppSourceEvidence,
    AppValidationFinding,
    AppValidationRun,
    PerformanceClassificationHistory,
    PerformanceClassificationRule,
    PerformanceRuleSet,
)
from app.modules.performance.router import _dataset_access, _error, _notify, _require
from app.modules.performance.services.intelligence import (
    PROGRAMMES,
    ROBOTS,
    aggregate,
    classify,
    row_view,
)
from app.modules.performance.services.report_exports import _pdf_document
from app.services.audit import record_event

router = APIRouter(prefix="/performance", tags=["Performance Intelligence"])


def _excel_text(value: object) -> object:
    if not isinstance(value, str):
        return value
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def _can_view_dataset(db, actor: Actor, dataset: Dataset) -> bool:
    if _dataset_access(db, actor, dataset):
        return True
    if (
        not ({"performance:read", "app.records.read"} & actor.permissions)
        or dataset.sensitivity == "highly_restricted"
        or dataset.archived_at is not None
    ):
        return False
    return (
        db.scalar(
            select(DatasetAuthorisation.id).where(
                DatasetAuthorisation.dataset_id == dataset.id,
                DatasetAuthorisation.purpose_id == dataset.permitted_purpose_id,
                DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
                DatasetAuthorisation.valid_from <= date.today(),
                DatasetAuthorisation.valid_until >= date.today(),
            )
        )
        is not None
    )


def _rows(
    actor: Actor,
    db,
    *,
    financial_year=None,
    reporting_period=None,
    programme=None,
    data_origin=None,
    data_origins=None,
    version_id=None,
    deduplicate=True,
    require_single_origin=True,
) -> list[AppPerformanceRecord]:
    if not ({"performance:read", "app.records.read"} & actor.permissions):
        raise _error("PERMISSION_DENIED", "You do not have access to performance records.", 403)
    today = date.today()
    authorised = (
        select(DatasetAuthorisation.id)
        .where(
            DatasetAuthorisation.dataset_id == Dataset.id,
            DatasetAuthorisation.purpose_id == Dataset.permitted_purpose_id,
            DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
            DatasetAuthorisation.valid_from <= today,
            DatasetAuthorisation.valid_until >= today,
        )
        .exists()
    )
    access_paths = []
    if "datasets:upload" in actor.permissions:
        access_paths.extend(
            (
                Dataset.owner_user_id == actor.user.id,
                Dataset.created_by == actor.user.id,
                Dataset.steward_user_id == actor.user.id,
            )
        )
    if "datasets:authorize" in actor.permissions:
        access_paths.append(
            select(DataOwnerAssignment.id)
            .where(
                DataOwnerAssignment.dataset_id == Dataset.id,
                DataOwnerAssignment.user_id == actor.user.id,
                DataOwnerAssignment.active.is_(True),
            )
            .exists()
        )
    can_access = or_(
        *(access_paths or [false()]),
        true() if "datasets:view_approved" in actor.permissions else false(),
    )
    active_grant = (
        select(DatasetAccessGrant.id)
        .where(
            DatasetAccessGrant.dataset_id == Dataset.id,
            DatasetAccessGrant.user_id == actor.user.id,
            DatasetAccessGrant.purpose_id == Dataset.permitted_purpose_id,
            DatasetAccessGrant.revoked_at.is_(None),
            DatasetAccessGrant.valid_from <= today,
            DatasetAccessGrant.valid_until >= today,
        )
        .exists()
    )
    # Match _can_view_dataset in SQL so dashboard loading does not issue one or
    # more authorization queries for every performance record returned.
    visible_dataset = and_(
        Dataset.archived_at.is_(None),
        Dataset.authorisation_status.in_(("approved", "approved_with_conditions")),
        authorised,
        or_(
            Dataset.sensitivity != "highly_restricted",
            and_(active_grant, can_access),
        ),
    )
    stmt = (
        select(AppPerformanceRecord, AppIngestionRun, Dataset, DatasetVersion)
        .join(AppIngestionRun, AppIngestionRun.id == AppPerformanceRecord.ingestion_run_id)
        .join(Dataset, Dataset.id == AppIngestionRun.dataset_id)
        .join(DatasetVersion, DatasetVersion.id == AppPerformanceRecord.source_dataset_version_id)
        .where(visible_dataset)
    )
    if financial_year:
        stmt = stmt.where(AppPerformanceRecord.financial_year == financial_year)
    if reporting_period:
        stmt = stmt.where(AppPerformanceRecord.reporting_period == reporting_period)
    if programme:
        stmt = stmt.where(AppPerformanceRecord.programme.ilike(f"%{programme}%"))
    if data_origin:
        stmt = stmt.where(AppPerformanceRecord.data_origin == data_origin)
    elif data_origins:
        stmt = stmt.where(AppPerformanceRecord.data_origin.in_(data_origins))
    if version_id:
        stmt = stmt.where(AppPerformanceRecord.source_dataset_version_id == version_id)
    if deduplicate:
        stmt = stmt.order_by(
            DatasetVersion.version_number.desc(), AppIngestionRun.created_at.desc()
        )
    found = db.execute(stmt).all()
    latest = {}
    visible_rows = []
    visible_by_dataset = {}
    for row, _run, dataset, _version in found:
        permitted = visible_by_dataset.get(dataset.id)
        if permitted is None:
            permitted = _can_view_dataset(db, actor, dataset)
            visible_by_dataset[dataset.id] = permitted
        if not permitted:
            continue
        if not deduplicate:
            visible_rows.append(row)
            continue
        key = (str(dataset.id), row.indicator_id, row.financial_year, row.reporting_period)
        latest.setdefault(key, row)
    rows = list(latest.values()) if deduplicate else visible_rows
    origins = {row.data_origin for row in rows}
    if require_single_origin and data_origin is None and len(origins) > 1:
        raise _error(
            "DATA_ORIGIN_FILTER_REQUIRED",
            "Select synthetic or operational records; mixed origins are not aggregated.",
            409,
        )
    return rows


def _rules(db, status="active"):
    rule_set = db.scalar(
        select(PerformanceRuleSet)
        .where(PerformanceRuleSet.status == status)
        .order_by(PerformanceRuleSet.version.desc())
        .limit(1)
    )
    rules = (
        db.scalars(
            select(PerformanceClassificationRule)
            .where(PerformanceClassificationRule.rule_set_id == rule_set.id)
            .order_by(PerformanceClassificationRule.priority)
        ).all()
        if rule_set
        else []
    )
    return rule_set, rules


@router.get("/overview/options")
def overview_options(actor: OnboardedActor, db: DbSession):
    if not ({"performance:read", "app.records.read"} & actor.permissions):
        raise _error("PERMISSION_DENIED", "You do not have access to performance records.", 403)
    source_rows = db.execute(
        select(
            AppPerformanceRecord.data_origin,
            AppPerformanceRecord.financial_year,
            AppPerformanceRecord.reporting_period,
            AppPerformanceRecord.source_dataset_version_id,
            Dataset,
        )
        .join(AppIngestionRun, AppIngestionRun.id == AppPerformanceRecord.ingestion_run_id)
        .join(Dataset, Dataset.id == AppIngestionRun.dataset_id)
        .join(DatasetVersion, DatasetVersion.id == AppPerformanceRecord.source_dataset_version_id)
        .where(Dataset.archived_at.is_(None))
        .where(AppPerformanceRecord.data_origin.in_(("SYNTHETIC", "OPERATIONAL", "UNCLASSIFIED")))
    ).all()
    visible_by_dataset = {}
    rows = []
    for origin, year, period, version_id, dataset in source_rows:
        permitted = visible_by_dataset.get(dataset.id)
        if permitted is None:
            permitted = _can_view_dataset(db, actor, dataset)
            visible_by_dataset[dataset.id] = permitted
        if permitted:
            rows.append((origin, year, period, version_id))
    version_ids = {row[3] for row in rows}
    return {
        "programmes": list(PROGRAMMES),
        "origins": sorted({row[0] for row in rows}),
        "financial_years": sorted({row[1] for row in rows if row[1]}, reverse=True),
        "periods": sorted({row[2] for row in rows if row[2]}),
        "versions": [
            {
                "id": str(version.id),
                "label": f"v{version.version_number} · {version.original_filename}",
            }
            for version in db.scalars(
                select(DatasetVersion)
                .where(DatasetVersion.id.in_(version_ids))
                .order_by(DatasetVersion.version_number.desc())
            ).all()
        ],
    }


@router.get("/overview")
def overview(
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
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
    rule_set, rules = _rules(db)
    result = aggregate(rows, rules)
    latest_import = (
        db.scalar(
            select(AppIngestionRun.created_at)
            .where(AppIngestionRun.id.in_({row.ingestion_run_id for row in rows}))
            .order_by(AppIngestionRun.created_at.desc())
            .limit(1)
        )
        if rows
        else None
    )
    version_ids = {row.source_dataset_version_id for row in rows}
    validation_runs = (
        db.scalars(
            select(AppValidationRun)
            .where(AppValidationRun.dataset_version_id.in_(version_ids))
            .order_by(AppValidationRun.completed_at.desc())
        ).all()
        if version_ids
        else []
    )
    latest_by_version = {}
    for validation_run in validation_runs:
        latest_by_version.setdefault(validation_run.dataset_version_id, validation_run)
    readiness_rank = {"BLOCKED": 0, "REVIEW_REQUIRED": 1, "READY": 2, "NOT_ASSESSED": 3}
    readiness_values = [
        (run.summary or {}).get("readiness", "NOT_ASSESSED") for run in latest_by_version.values()
    ]
    result["readiness"] = (
        min(readiness_values, key=lambda value: readiness_rank.get(value, 3))
        if readiness_values
        else "NOT_ASSESSED"
    )
    result["readiness_reasons"] = [
        reason
        for run in latest_by_version.values()
        for reason in (run.summary or {}).get("readiness_reasons", [])
    ]
    validation_ids = [run.id for run in latest_by_version.values()]
    unresolved = (
        db.scalars(
            select(AppValidationFinding).where(
                AppValidationFinding.validation_run_id.in_(validation_ids),
                AppValidationFinding.status.not_in(("RESOLVED", "resolved", "exception_accepted")),
            )
        ).all()
        if validation_ids
        else []
    )
    finding_counts = defaultdict(int)
    for finding in unresolved:
        if finding.indicator_id:
            finding_counts[finding.indicator_id] += 1
    records_by_indicator = {
        item["indicator_id"]: item for item in result["records"] if item.get("indicator_id")
    }
    for indicator_id, count in finding_counts.items():
        item = records_by_indicator.get(indicator_id)
        if item:
            item["data_quality_status"] = (
                f"{item['data_quality_status']}; {count} unresolved finding(s)"
            )
            item["concern_reason"] = f"{count} unresolved validation finding(s)"
            if item not in result["attention"]:
                result["attention"].append(item)
    result["data_quality_concerns"] = len(
        set(finding_counts)
        | {
            item["indicator_id"]
            for item in result["records"]
            if item.get("calculation_state")
            in {"invalid", "missing", "zero_denominator", "unknown_methodology"}
        }
    )
    result.update(
        {
            "financial_year": financial_year,
            "reporting_period": reporting_period,
            "dataset_version_id": str(dataset_version_id) if dataset_version_id else None,
            "last_updated_at": latest_import.isoformat() if latest_import else None,
            "rule_set": {
                "id": str(rule_set.id),
                "version": rule_set.version,
                "provisional": rule_set.provisional,
            }
            if rule_set
            else None,
            "programmes_available": list(PROGRAMMES),
        }
    )
    record_event(
        db,
        request,
        "performance.dashboard.viewed",
        "success",
        actor_user_id=actor.user.id,
        details={
            "financial_year": financial_year,
            "reporting_period": reporting_period,
            "origin": result["data_origin"],
        },
    )
    db.commit()
    return result


@router.get("/overview/kpis")
def overview_kpis(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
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
    return {
        key: value
        for key, value in aggregate(rows, _rules(db)[1]).items()
        if key not in {"records", "attention", "programmes", "distribution"}
    }


@router.get("/overview/programmes")
def overview_programmes(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        version_id=dataset_version_id,
    )
    return aggregate(rows, _rules(db)[1])["programmes"]


@router.get("/overview/distribution")
def overview_distribution(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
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
    return aggregate(rows, _rules(db)[1])["distribution"]


@router.get("/overview/trends")
def overview_trends(
    actor: OnboardedActor,
    db: DbSession,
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
    grouped = defaultdict(list)
    for row in rows:
        if row.indicator_id:
            grouped[row.indicator_id].append(row)
    order = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "SIX_MONTHLY": 5, "NINE_MONTHLY": 6, "ANNUAL": 7}
    series = []
    for indicator_id, records in grouped.items():
        comparable = {
            row.reporting_period: row
            for row in records
            if row.reporting_period and row.calculated_achievement_percentage is not None
        }
        methods = {row.calculation_method for row in records}
        units = {row.unit_of_measure for row in records}
        if len(comparable) < 2 or len(methods) > 1 or len(units) > 1:
            continue
        series.append(
            {
                "indicator_id": indicator_id,
                "indicator": records[0].indicator_name,
                "unit": records[0].unit_of_measure,
                "method": records[0].calculation_method,
                "values": [
                    {
                        "period": period,
                        "achievement": str(comparable[period].calculated_achievement_percentage),
                    }
                    for period in sorted(comparable, key=lambda p: order.get(p.upper(), 99))
                ],
            }
        )
    return {
        "series": sorted(series, key=lambda item: item["indicator_id"])[:12],
        "note": (
            "Only indicators with at least two periods and a consistent unit and "
            "calculation method are compared. Values are achievement percentages, "
            "not an organisation-wide sum."
        ),
    }


@router.get("/overview/attention")
def overview_attention(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
        version_id=dataset_version_id,
    )
    return aggregate(rows, _rules(db)[1])["attention"]


@router.get("/overview/export")
def overview_export(
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    format: str = "xlsx",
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
    data = aggregate(rows, _rules(db)[1])
    origin = data["data_origin"]
    if format.lower() == "pdf":
        lines = [
            "CHIETA DATA LAB | ORGANISATIONAL PERFORMANCE OVERVIEW",
            f"Financial year: {financial_year or 'All'} | Period: {reporting_period or 'All'}",
            f"Data origin: {origin}",
            f"Dataset version: {dataset_version_id or 'Latest available'}",
            f"Indicators: {data['total_indicators']} | Valid reported: {data['valid_reported']}",
            f"Meeting target: {data['meeting_target']} | Below target: {data['below_target']}",
            f"Data concerns: {data['data_quality_concerns']} | Readiness: {data['readiness']}",
        ]
        if origin == "SYNTHETIC":
            lines.append("SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY")
        lines += [
            (
                f"{p['programme']}: {p['total_indicators']} indicators; "
                f"additive target {p['additive_target']}; actual {p['additive_actual']}"
            )
            for p in data["programmes"]
        ]
        lines += [
            f"Classification {item['status']}: {item['count']}" for item in data["distribution"]
        ]
        for comparison in data["target_actual_by_unit"]:
            lines.append(f"Target and actual ({comparison['unit']})")
            lines.extend(
                f"{item['programme']}: target {item['target']}; actual {item['actual']}"
                for item in comparison["programmes"]
            )
        lines += [
            (
                f"Attention: {i['indicator_id']} | {i['programme']} | "
                f"{i['classification_label']} | {i['data_quality_status']}"
            )
            for i in data["attention"]
        ]
        payload, mime, ext = (
            _pdf_document([lines[index : index + 45] for index in range(0, len(lines), 45)]),
            "application/pdf",
            "pdf",
        )
    else:
        book = Workbook()
        summary = book.active
        summary.title = "Overview"
        summary.append(["Data origin", origin])
        summary.append(["Financial year", financial_year or "All"])
        summary.append(["Reporting period", reporting_period or "All"])
        summary.append(
            [
                "Dataset version",
                str(dataset_version_id) if dataset_version_id else "Latest available",
            ]
        )
        if origin == "SYNTHETIC":
            summary.append(
                ["Notice", "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY"]
            )
        for key in (
            "total_indicators",
            "valid_reported",
            "meeting_target",
            "below_target",
            "ahead_of_schedule",
            "data_quality_concerns",
            "readiness",
        ):
            summary.append([key, str(data[key])])
        programmes_sheet = book.create_sheet("Programmes")
        programmes_sheet.append(
            [
                "Programme",
                "Total indicators",
                "Valid reported",
                "Additive target",
                "Additive actual",
                "Meeting target",
                "Below target",
            ]
        )
        for p in data["programmes"]:
            programmes_sheet.append(
                [
                    _excel_text(p["programme"]),
                    p["total_indicators"],
                    p["valid_reported"],
                    p["additive_target"],
                    p["additive_actual"],
                    p["meeting_target"],
                    p["below_target"],
                ]
            )
        distribution_sheet = book.create_sheet("Distribution")
        distribution_sheet.append(["Classification", "Indicator count"])
        for item in data["distribution"]:
            distribution_sheet.append([_excel_text(item["status"]), item["count"]])
        targets_sheet = book.create_sheet("Target vs actual")
        targets_sheet.append(["Unit", "Programme", "Target", "Actual"])
        for comparison in data["target_actual_by_unit"]:
            for item in comparison["programmes"]:
                targets_sheet.append(
                    [
                        _excel_text(comparison["unit"]),
                        _excel_text(item["programme"]),
                        _excel_text(item["target"]),
                        _excel_text(item["actual"]),
                    ]
                )
        attention_sheet = book.create_sheet("Management attention")
        attention_sheet.append(
            [
                "Indicator ID",
                "Indicator",
                "Programme",
                "Target",
                "Actual",
                "Variance",
                "Performance status",
                "Data quality",
            ]
        )
        for item in data["attention"]:
            attention_sheet.append(
                [
                    _excel_text(item["indicator_id"]),
                    _excel_text(item["indicator"]),
                    _excel_text(item["programme"]),
                    _excel_text(item["period_target"]),
                    _excel_text(item["period_actual"]),
                    _excel_text(item["variance"]),
                    _excel_text(item["classification_label"]),
                    _excel_text(item["data_quality_status"]),
                ]
            )
        stream = BytesIO()
        book.save(stream)
        payload, mime, ext = (
            stream.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xlsx",
        )
    record_event(
        db,
        request,
        "performance.dashboard.exported",
        "success",
        actor_user_id=actor.user.id,
        details={
            "format": ext,
            "origin": origin,
            "financial_year": financial_year,
            "reporting_period": reporting_period,
        },
    )
    db.commit()
    return Response(
        payload,
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename=chieta-overview.{ext}"},
    )


@router.get("/scorecard")
def scorecard(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    search: str | None = None,
    status: str | None = None,
    category: str | None = None,
    unit: str | None = None,
    min_achievement: Decimal | None = None,
    max_achievement: Decimal | None = None,
    data_quality_concerns: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=250),
    sort: str = "indicator_id",
    direction: str = "asc",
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
    if search:
        term = search.casefold()
        items = [
            item
            for item in items
            if term in str(item.get("indicator_id") or "").casefold()
            or term in str(item.get("indicator") or "").casefold()
        ]
    if status:
        items = [item for item in items if item["performance_status"] == status]
    if category:
        items = [item for item in items if item["category"] == category]
    if unit:
        items = [item for item in items if item["unit"] == unit]
    if min_achievement is not None:
        items = [
            item
            for item in items
            if item["achievement_percentage"] is not None
            and Decimal(str(item["achievement_percentage"])) >= min_achievement
        ]
    if max_achievement is not None:
        items = [
            item
            for item in items
            if item["achievement_percentage"] is not None
            and Decimal(str(item["achievement_percentage"])) < max_achievement
        ]
    if data_quality_concerns:
        items = [
            item
            for item in items
            if item["calculation_state"]
            in {"invalid", "missing", "zero_denominator", "unknown_methodology"}
        ]
    allowed = {
        "indicator_id",
        "programme",
        "category",
        "achievement_percentage",
        "period_actual",
        "period_target",
        "performance_status",
    }
    if sort in allowed:
        items.sort(key=lambda item: str(item.get(sort) or ""), reverse=direction.lower() == "desc")
    return {
        "items": items[(page - 1) * page_size : page * page_size],
        "total": len(items),
        "page": page,
        "page_size": page_size,
        "data_origin": next(iter({item["data_origin"] for item in items}), data_origin),
        "rule_set_version": ruleset.version if ruleset else None,
    }


def _record(actor: Actor, db, record_id: UUID):
    result = db.execute(
        select(AppPerformanceRecord, AppIngestionRun, Dataset)
        .join(AppIngestionRun, AppIngestionRun.id == AppPerformanceRecord.ingestion_run_id)
        .join(Dataset, Dataset.id == AppIngestionRun.dataset_id)
        .where(AppPerformanceRecord.id == record_id)
    ).first()
    if not result or not _can_view_dataset(db, actor, result[2]):
        raise _error("INDICATOR_NOT_FOUND", "The indicator record could not be found.", 404)
    return result[0], result[1], result[2]


@router.get("/scorecard/indicators/{record_id}")
def indicator_detail(record_id: UUID, actor: OnboardedActor, db: DbSession, request: Request):
    row, run, _dataset = _record(actor, db, record_id)
    rule_set, rules = _rules(db)
    record_event(
        db,
        request,
        "performance.indicator.viewed",
        "success",
        actor_user_id=actor.user.id,
        details={
            "record_id": str(row.id),
            "dataset_version_id": str(row.source_dataset_version_id),
        },
    )
    db.commit()
    findings = db.scalars(
        select(AppValidationFinding)
        .join(AppValidationRun, AppValidationRun.id == AppValidationFinding.validation_run_id)
        .where(
            AppValidationRun.ingestion_run_id == run.id,
            AppValidationFinding.indicator_id == row.indicator_id,
        )
    ).all()
    return {
        **row_view(row, rules),
        "dataset_id": str(_dataset.id),
        "rule_set_version": rule_set.version if rule_set else None,
        "findings": [
            {
                "id": str(f.id),
                "severity": f.severity,
                "status": f.status,
                "description": f.description,
                "recommended_action": f.recommended_action,
                "data_origin": f.data_origin,
            }
            for f in findings
        ],
    }


@router.get("/scorecard/indicators/{record_id}/history")
def indicator_history(record_id: UUID, actor: OnboardedActor, db: DbSession):
    row, _run, _dataset = _record(actor, db, record_id)
    history = db.scalars(
        select(PerformanceClassificationHistory)
        .where(PerformanceClassificationHistory.performance_record_id == row.id)
        .order_by(PerformanceClassificationHistory.classified_at.desc())
    ).all()
    return [
        {
            "financial_year": item.financial_year,
            "reporting_period": item.reporting_period,
            "classification": item.classification,
            "explanation": item.explanation,
            "rule_set_id": str(item.rule_set_id),
            "classified_at": item.classified_at.isoformat(),
        }
        for item in history
    ]


@router.get("/scorecard/indicators/{record_id}/evidence")
def indicator_evidence(record_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "app.evidence.read")
    row, run, _dataset = _record(actor, db, record_id)
    items = db.scalars(
        select(AppSourceEvidence).where(
            AppSourceEvidence.performance_record_id == row.id,
            AppSourceEvidence.ingestion_run_id == run.id,
        )
    ).all()
    return [
        {
            "id": str(item.id),
            "filename": item.original_filename,
            "worksheet": item.worksheet_name,
            "cell": item.cell_address,
            "field": item.field_name,
            "row": item.row_number,
            "data_origin": item.data_origin,
        }
        for item in items
    ]


@router.get("/scorecard/export")
def scorecard_export(
    actor: OnboardedActor,
    db: DbSession,
    request: Request,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    programme: str | None = None,
    data_origin: str | None = None,
    dataset_version_id: UUID | None = None,
    search: str | None = None,
    category: str | None = None,
    unit: str | None = None,
    status: str | None = None,
    format: str = "xlsx",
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
    items = [row_view(row, _rules(db)[1]) for row in rows]
    if category:
        items = [item for item in items if item["category"] == category]
    if unit:
        items = [item for item in items if item["unit"] == unit]
    if status:
        items = [item for item in items if item["performance_status"] == status]
    if search:
        items = [
            item
            for item in items
            if search.casefold() in str(item["indicator_id"]).casefold()
            or search.casefold() in str(item["indicator"]).casefold()
        ]
    origin = next(iter({item["data_origin"] for item in items}), "UNCLASSIFIED")
    if format.lower() == "pdf":
        lines = [
            "CHIETA DATA LAB | MASTER APP INDICATOR SCORECARD",
            f"Financial year: {financial_year or 'All'} | Period: {reporting_period or 'All'}",
        ]
        if origin == "SYNTHETIC":
            lines.append("SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY")
        lines += [
            (
                f"{i['indicator_id']} | {i['indicator']} | {i['programme']} | "
                f"Target {i['period_target']} | Actual {i['period_actual']} | "
                f"Status {i['classification_label']}"
            )
            for i in items
        ]
        payload = _pdf_document([lines[index : index + 45] for index in range(0, len(lines), 45)])
        mime, ext = "application/pdf", "pdf"
    else:
        book = Workbook()
        sheet = book.active
        sheet.title = "APP Scorecard"
        sheet.append(["Data origin", _excel_text(origin)])
        if origin == "SYNTHETIC":
            sheet.append(["Notice", "SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY"])
        fields = [
            "indicator_id",
            "indicator",
            "programme",
            "category",
            "unit",
            "annual_target",
            "period_target",
            "period_actual",
            "variance",
            "achievement_percentage",
            "classification_label",
            "data_quality_status",
        ]
        sheet.append(fields)
        for item in items:
            values = [str(item.get(field) or "") for field in fields]
            sheet.append([_excel_text(value) for value in values])
        buffer = BytesIO()
        book.save(buffer)
        payload = buffer.getvalue()
        mime, ext = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    record_event(
        db,
        request,
        "performance.scorecard.exported",
        "success",
        actor_user_id=actor.user.id,
        details={"format": ext, "origin": origin, "count": len(items)},
    )
    db.commit()
    return Response(
        payload,
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename=chieta-scorecard.{ext}"},
    )


@router.get("/classifications")
def classifications(
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
    )
    ids = [row.id for row in rows]
    history = (
        db.scalars(
            select(PerformanceClassificationHistory)
            .where(PerformanceClassificationHistory.performance_record_id.in_(ids))
            .order_by(PerformanceClassificationHistory.classified_at.desc())
        ).all()
        if ids
        else []
    )
    return [
        {
            "indicator_id": item.indicator_id,
            "financial_year": item.financial_year,
            "reporting_period": item.reporting_period,
            "classification": item.classification,
            "explanation": item.explanation,
            "rule_set_id": str(item.rule_set_id),
            "rule_id": str(item.rule_id) if item.rule_id else None,
            "classified_at": item.classified_at.isoformat(),
        }
        for item in history
    ]


@router.get("/classifications/{indicator_id}")
def indicator_classifications(
    indicator_id: str,
    actor: OnboardedActor,
    db: DbSession,
    financial_year: str | None = None,
    reporting_period: str | None = None,
    data_origin: str | None = None,
):
    rows = _rows(
        actor,
        db,
        financial_year=financial_year,
        reporting_period=reporting_period,
        data_origin=data_origin,
    )
    ids = [row.id for row in rows if row.indicator_id == indicator_id]
    history = (
        db.scalars(
            select(PerformanceClassificationHistory)
            .where(PerformanceClassificationHistory.performance_record_id.in_(ids))
            .order_by(PerformanceClassificationHistory.classified_at.desc())
        ).all()
        if ids
        else []
    )
    return [
        {
            "classification": item.classification,
            "explanation": item.explanation,
            "rule_set_id": str(item.rule_set_id),
            "rule_id": str(item.rule_id) if item.rule_id else None,
            "classified_at": item.classified_at.isoformat(),
        }
        for item in history
    ]


@router.post("/classifications/recalculate")
def recalculate_classifications(
    payload: dict,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
):
    _require(actor, "app.validation.run")
    rows = _rows(
        actor,
        db,
        financial_year=payload.get("financial_year"),
        reporting_period=payload.get("reporting_period"),
        programme=payload.get("programme"),
        data_origin=payload.get("data_origin"),
    )
    rule_set, rules = _rules(db, status="active")
    if not rule_set or not rules:
        raise _error("ACTIVE_RULES_REQUIRED", "An active classification rule set is required.", 409)
    created = 0
    for row in rows:
        robot, explanation, rule = classify(row, rules)
        if robot == "unclassified":
            continue
        db.add(
            PerformanceClassificationHistory(
                performance_record_id=row.id,
                dataset_version_id=row.source_dataset_version_id,
                rule_set_id=rule_set.id,
                rule_id=rule.id if rule else None,
                indicator_id=row.indicator_id or "unknown",
                financial_year=row.financial_year,
                reporting_period=row.reporting_period,
                calculated_value=row.calculated_achievement_percentage,
                classification=robot,
                explanation=explanation,
                calculation_method=row.calculation_method,
            )
        )
        created += 1
    record_event(
        db,
        request,
        "performance.classification.recalculated",
        "success",
        actor_user_id=actor.user.id,
        details={
            "rule_set_version": rule_set.version,
            "result_count": created,
            "origin": payload.get("data_origin"),
        },
    )
    _notify(
        db,
        actor.user.id,
        "APP classifications recalculated",
        f"Classification recalculation completed for {created} accessible indicator record(s).",
        "/performance/scorecard",
    )
    db.commit()
    return {
        "created": created,
        "rule_set_version": rule_set.version,
        "message": "Historical classifications were appended; previous results remain available.",
    }


@router.get("/status-rules")
def status_rules(actor: OnboardedActor, db: DbSession):
    _require(actor, "rulesets.read")
    sets = db.scalars(select(PerformanceRuleSet).order_by(PerformanceRuleSet.version.desc())).all()
    return [
        {
            "id": str(s.id),
            "code": s.code,
            "name": s.name,
            "version": s.version,
            "status": s.status,
            "provisional": s.provisional,
            "effective_financial_year": s.effective_financial_year,
            "effective_reporting_period": s.effective_reporting_period,
            "change_rationale": s.change_rationale,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "rules": [
                {
                    "id": str(r.id),
                    "robot_id": r.robot_id,
                    "label": r.label,
                    "description": r.description,
                    "colour": r.colour,
                    "minimum": str(r.minimum) if r.minimum is not None else None,
                    "maximum": str(r.maximum) if r.maximum is not None else None,
                    "direction": r.direction,
                    "methodology": r.methodology,
                    "priority": r.priority,
                    "enabled": r.enabled,
                }
                for r in db.scalars(
                    select(PerformanceClassificationRule)
                    .where(PerformanceClassificationRule.rule_set_id == s.id)
                    .order_by(PerformanceClassificationRule.priority)
                ).all()
            ],
        }
        for s in sets
    ]


@router.post("/status-rules")
def create_status_rules(
    payload: dict,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
):
    _require(actor, "rulesets.create")
    latest = db.scalar(
        select(PerformanceRuleSet).order_by(PerformanceRuleSet.version.desc()).limit(1)
    )
    version = (latest.version + 1) if latest else 1
    rule_set = PerformanceRuleSet(
        id=uuid4(),
        name=str(payload.get("name") or "Four-robot development rules"),
        version=version,
        status="draft",
        provisional=True,
        effective_financial_year=payload.get("effective_financial_year"),
        effective_reporting_period=payload.get("effective_reporting_period"),
        change_rationale=str(payload.get("change_rationale") or ""),
        created_by=actor.user.id,
        updated_by=actor.user.id,
    )
    db.add(rule_set)
    db.flush()
    inputs = payload.get("rules") or []
    if latest and not inputs:
        inputs = [
            {
                "robot_id": r.robot_id,
                "label": r.label,
                "description": r.description,
                "colour": r.colour,
                "minimum": r.minimum,
                "maximum": r.maximum,
                "direction": r.direction,
                "methodology": r.methodology,
                "priority": r.priority,
                "enabled": r.enabled,
            }
            for r in db.scalars(
                select(PerformanceClassificationRule).where(
                    PerformanceClassificationRule.rule_set_id == latest.id
                )
            ).all()
        ]
    expected_robots = {robot_id for robot_id, _label, _colour in ROBOTS}
    if len(inputs) != 4 or {item.get("robot_id") for item in inputs} != expected_robots:
        raise _error(
            "FOUR_ROBOT_RULES_REQUIRED",
            "A rule version must define each of the four approved robot identifiers exactly once.",
            422,
        )
    for item in inputs:
        try:
            minimum = (
                Decimal(str(item["minimum"])) if item.get("minimum") not in (None, "") else None
            )
            maximum = (
                Decimal(str(item["maximum"])) if item.get("maximum") not in (None, "") else None
            )
        except (InvalidOperation, ValueError):
            raise _error("INVALID_THRESHOLD", "Rule thresholds must be numeric.", 422) from None
        if (minimum is not None and not minimum.is_finite()) or (
            maximum is not None and not maximum.is_finite()
        ):
            raise _error("INVALID_THRESHOLD", "Rule thresholds must be finite numbers.", 422)
        if minimum is not None and maximum is not None and minimum >= maximum:
            raise _error("INVALID_THRESHOLD", "A rule minimum must be lower than its maximum.", 422)
        colour = str(item.get("colour", ""))
        label = str(item.get("label", "")).strip()
        if (
            len(label) > 80
            or not label
            or len(colour) != 7
            or not colour.startswith("#")
            or any(char not in "#0123456789abcdefABCDEF" for char in colour)
        ):
            raise _error(
                "INVALID_RULE_PRESENTATION", "Rule labels and six-digit colours are required.", 422
            )
        db.add(
            PerformanceClassificationRule(
                rule_set_id=rule_set.id,
                robot_id=item["robot_id"],
                label=label,
                description=item.get("description", ""),
                colour=colour,
                minimum=minimum,
                maximum=maximum,
                direction=item.get("direction", "higher_is_better"),
                methodology=item.get("methodology") or None,
                priority=item.get("priority", 0),
                enabled=item.get("enabled", True),
            )
        )
    record_event(
        db,
        request,
        "performance.status_rule.created",
        "success",
        actor_user_id=actor.user.id,
        details={"version": version, "change_rationale": rule_set.change_rationale[:240]},
    )
    db.commit()
    return {"id": str(rule_set.id), "version": version, "status": "draft", "provisional": True}


@router.put("/status-rules/{rule_set_id}")
def update_status_rules(
    rule_set_id: UUID,
    payload: dict,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
):
    _require(actor, "rulesets.update")
    if db.get(PerformanceRuleSet, rule_set_id) is None:
        raise _error("RULE_SET_NOT_FOUND", "The rule set could not be found.", 404)
    # Configuration updates are immutable: save the submitted rules as a new draft version.
    result = create_status_rules(payload, actor, db, request)
    record_event(
        db,
        request,
        "performance.status_rule.updated",
        "success",
        actor_user_id=actor.user.id,
        details={"rule_set_id": result["id"], "version": result["version"]},
    )
    db.commit()
    return result


@router.get("/status-rules/{rule_set_id}/versions")
def rule_versions(rule_set_id: UUID, actor: OnboardedActor, db: DbSession):
    _require(actor, "rulesets.read")
    selected = db.get(PerformanceRuleSet, rule_set_id)
    if not selected:
        raise _error("RULE_SET_NOT_FOUND", "The rule set could not be found.", 404)
    return status_rules(actor, db)


@router.get("/status-rules/{rule_set_id}")
def get_status_rule_set(rule_set_id: UUID, actor: OnboardedActor, db: DbSession):
    selected = db.get(PerformanceRuleSet, rule_set_id)
    if selected is None:
        raise _error("RULE_SET_NOT_FOUND", "The rule set could not be found.", 404)
    return next(
        (item for item in status_rules(actor, db) if item["id"] == str(rule_set_id)),
        None,
    )


@router.post("/status-rules/{rule_set_id}/test")
def test_status_rules(
    rule_set_id: UUID,
    payload: dict,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
):
    _require(actor, "rulesets.test")
    rule_set = db.get(PerformanceRuleSet, rule_set_id)
    if not rule_set:
        raise _error("RULE_SET_NOT_FOUND", "The rule set could not be found.", 404)
    rules = db.scalars(
        select(PerformanceClassificationRule).where(
            PerformanceClassificationRule.rule_set_id == rule_set.id
        )
    ).all()
    try:
        value = Decimal(str(payload.get("achievement_percentage")))
    except (InvalidOperation, ValueError):
        raise _error("INVALID_TEST_VALUE", "Enter a numeric achievement percentage.", 422) from None
    if not value.is_finite():
        raise _error("INVALID_TEST_VALUE", "Enter a finite achievement percentage.", 422)
    method = str(payload.get("methodology", "sum"))
    candidate = AppPerformanceRecord(
        calculation_state="valid",
        calculation_method=method,
        calculated_achievement_percentage=value,
        period_target=Decimal(100),
        period_actual=value,
    )
    robot, explanation, rule = classify(candidate, rules, direction=payload.get("direction"))
    record_event(
        db,
        request,
        "performance.status_rule.tested",
        "success",
        actor_user_id=actor.user.id,
        details={"rule_set_version": rule_set.version, "robot_id": robot},
    )
    db.commit()
    return {
        "robot_id": robot,
        "label": rule.label if rule else robot,
        "threshold": {
            "minimum": str(rule.minimum) if rule and rule.minimum is not None else None,
            "maximum": str(rule.maximum) if rule and rule.maximum is not None else None,
        },
        "explanation": explanation,
        "provisional": rule_set.provisional,
    }


@router.post("/status-rules/{rule_set_id}/{action}")
def rule_workflow(
    rule_set_id: UUID,
    action: str,
    payload: dict,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
):
    rule_set = db.get(PerformanceRuleSet, rule_set_id)
    if not rule_set:
        raise _error("RULE_SET_NOT_FOUND", "The rule set could not be found.", 404)
    if action == "submit":
        _require(actor, "rulesets.update")
        if rule_set.status != "draft":
            raise _error("INVALID_RULE_STATE", "Only a draft can be submitted.", 409)
        rule_set.status = "under_review"
        event = "performance.status_rule.submitted"
        reviewers = db.scalars(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.status == "active", Role.code == "executive")
            .distinct()
        ).all()
        for reviewer in reviewers:
            _notify(
                db,
                reviewer.id,
                "Performance rules submitted for review",
                "A provisional classification rule version is ready for review.",
                "/performance/configuration/status-rules",
            )
    elif action == "approve":
        _require(actor, "reports:approve")
        if rule_set.status != "under_review":
            raise _error("INVALID_RULE_STATE", "Only a submitted rule set can be approved.", 409)
        rule_set.status = "approved"
        rule_set.approved_by = actor.user.id
        event = "performance.status_rule.approved"
        _notify(
            db,
            rule_set.created_by,
            "Performance rule version approved",
            f"Classification rule version {rule_set.version} was approved.",
            "/performance/configuration/status-rules",
        )
    elif action == "activate":
        _require(actor, "rulesets.update")
        if rule_set.status != "approved":
            raise _error(
                "INVALID_RULE_STATE", "A rule set must be approved before activation.", 409
            )
        for active in db.scalars(
            select(PerformanceRuleSet).where(PerformanceRuleSet.status == "active")
        ).all():
            active.status = "retired"
        rule_set.status = "active"
        rule_set.effective_at = datetime.now(UTC)
        event = "performance.status_rule.activated"
        _notify(
            db,
            rule_set.created_by,
            "Performance rule version activated",
            f"Classification rule version {rule_set.version} is now active.",
            "/performance/configuration/status-rules",
        )
    else:
        raise _error("INVALID_ACTION", "Unknown status-rule workflow action.", 404)
    rule_set.updated_by = actor.user.id
    record_event(
        db,
        request,
        event,
        "success",
        actor_user_id=actor.user.id,
        details={"version": rule_set.version},
    )
    db.commit()
    return {"id": str(rule_set.id), "status": rule_set.status, "version": rule_set.version}
