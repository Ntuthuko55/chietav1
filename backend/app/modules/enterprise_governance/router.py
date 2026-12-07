"""Audited governance and administration APIs backed by persisted platform data."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.core.config import get_settings
from app.db.session import database_status
from app.models.identity import AuditEvent, User
from app.modules.catalogue.models import (
    Dataset,
    DatasetColumn,
    DatasetLineageNode,
    DatasetVersion,
    IngestionFinding,
    UploadSession,
)
from app.modules.catalogue.services.malware_scan_service import MalwareScanner
from app.modules.catalogue.services.storage_service import StorageError, get_storage_service
from app.modules.enterprise_governance.models import (
    GovernanceDataSource,
    GovernanceDictionaryEntry,
    GovernanceDictionaryHistory,
    GovernanceIntegrationExecution,
    GovernanceJobDefinition,
    GovernanceJobRun,
    GovernanceQualityIssue,
    GovernanceQualityRule,
    GovernanceQualityRun,
    GovernanceWorkerHeartbeat,
)
from app.modules.enterprise_governance.schemas import (
    DictionaryEntryCreate,
    DictionaryEntryResponse,
    DictionaryEntryUpdate,
    DictionaryHistoryResponse,
    IntegrationExecutionResponse,
    JobDefinitionCreate,
    JobDefinitionResponse,
    JobRunResponse,
    QualityIssueUpdate,
    QualityRuleCreate,
    QualityRuleResponse,
    QualityRunResponse,
    SourceCreate,
    SourceResponse,
    SourceUpdate,
)
from app.services.audit import record_event

router = APIRouter(tags=["Enterprise Governance"])


def _require(actor: Actor, permission: str) -> None:
    if permission not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_REQUIRED",
                "message": "You do not have permission to access this governance function.",
            },
        )


def _source_response(source: GovernanceDataSource) -> dict[str, object]:
    return {
        "id": source.id,
        "name": source.name,
        "source_type": source.source_type,
        "description": source.description,
        "owner": source.owner,
        "integration_method": source.integration_method,
        "enabled": source.enabled,
        # A registry entry is not proof of a live connection.
        "connection_status": "adapter_unavailable",
        "secret_reference_configured": bool(source.secret_reference),
        "is_synthetic": source.is_synthetic,
        "created_at": source.created_at,
    }


def _storage_health() -> str:
    try:
        return get_storage_service().health_status()
    except StorageError:
        return "unavailable"


def _queue_job_run(
    db: Session,
    job: GovernanceJobDefinition,
    actor_id: UUID | None,
    *,
    attempt: int = 1,
) -> GovernanceJobRun:
    run = GovernanceJobRun(
        job_id=job.id,
        dataset_id=job.dataset_id,
        status="pending",
        attempt=attempt,
        requested_by=actor_id,
        is_synthetic=job.is_synthetic,
    )
    db.add(run)
    db.flush()
    return run


def _dictionary_snapshot(entry: GovernanceDictionaryEntry) -> dict[str, object]:
    return {
        "dataset_id": str(entry.dataset_id) if entry.dataset_id else None,
        "field_name": entry.field_name,
        "display_name": entry.display_name,
        "data_type": entry.data_type,
        "description": entry.description,
        "business_definition": entry.business_definition,
        "validation_rules": entry.validation_rules,
        "mandatory": entry.mandatory,
        "sensitivity": entry.sensitivity,
        "owner": entry.owner,
    }


def _visible_dataset_ids(db: Session, actor: Actor) -> set[UUID]:
    from app.modules.catalogue.router import _permission_to_view_dataset

    datasets = db.scalars(select(Dataset).where(Dataset.archived_at.is_(None))).all()
    return {dataset.id for dataset in datasets if _permission_to_view_dataset(actor, dataset, db)}


@router.get("/governance/dashboard")
def governance_dashboard(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "governance:read")
    sources = db.scalar(select(func.count()).select_from(GovernanceDataSource)) or 0
    datasets = db.scalar(select(func.count()).select_from(Dataset)) or 0
    pending = (
        db.scalar(
            select(func.count())
            .select_from(Dataset)
            .where(Dataset.quality_status.in_(["not_assessed", "pending", "requires_validation"]))
        )
        or 0
    )
    findings = db.scalar(select(func.count()).select_from(IngestionFinding)) or 0
    unresolved = (
        db.scalar(
            select(func.count())
            .select_from(IngestionFinding)
            .where(
                IngestionFinding.severity.in_(["critical", "high"]),
                IngestionFinding.status == "open",
            )
        )
        or 0
    )
    open_quality_issues = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceQualityIssue)
            .where(GovernanceQualityIssue.status == "open")
        )
        or 0
    )
    rules = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceQualityRule)
            .where(GovernanceQualityRule.enabled.is_(True))
        )
        or 0
    )
    jobs = db.scalar(select(func.count()).select_from(GovernanceJobDefinition)) or 0
    successful_runs = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceJobRun)
            .where(GovernanceJobRun.status == "completed")
        )
        or 0
    )
    failed_runs = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceJobRun)
            .where(GovernanceJobRun.status == "failed")
        )
        or 0
    )
    pending_runs = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceJobRun)
            .where(GovernanceJobRun.status == "pending")
        )
        or 0
    )
    running_runs = (
        db.scalar(
            select(func.count())
            .select_from(GovernanceJobRun)
            .where(GovernanceJobRun.status == "running")
        )
        or 0
    )
    recent_audit = (
        db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.created_at >= func.now() - text("interval '7 days'"))
        )
        or 0
    )
    heartbeat = db.scalar(select(func.max(GovernanceWorkerHeartbeat.last_seen_at)))
    worker_active = bool(heartbeat and heartbeat >= datetime.now(UTC) - timedelta(seconds=60))
    limitations = [
        "No external integration adapter is configured.",
        "No backup provider or infrastructure metrics source is configured.",
        "Counts reflect persisted catalogue ingestion findings; APP validation findings remain "
        "in the APP validation workspace.",
    ]
    if not worker_active:
        limitations.append("No governance worker heartbeat has been recorded recently.")
    return {
        "data": {
            "registered_sources": sources,
            "active_integrations": None,
            "failed_integrations": None,
            "datasets": datasets,
            "datasets_requiring_validation": pending,
            "recorded_ingestion_findings": findings,
            "critical_or_high_ingestion_findings": unresolved,
            "open_quality_rule_issues": open_quality_issues,
            "enabled_quality_rules": rules,
            "registered_jobs": jobs,
            "job_runner": "active" if worker_active else "not_running",
            "jobs_completed": successful_runs,
            "jobs_failed": failed_runs,
            "jobs_pending": pending_runs,
            "jobs_running": running_runs,
            "worker_heartbeat": heartbeat,
            "audit_events_last_7_days": recent_audit,
            "api_health": "healthy",
            "database_health": database_status(),
            "storage_health": _storage_health(),
            "backup_status": "not_configured",
            "operational_metrics": "not_configured",
        },
        "limitations": limitations,
    }


@router.get("/governance/data-quality")
def data_quality(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "governance:quality.manage")
    visible_ids = _visible_dataset_ids(db, actor)
    rows = db.execute(
        select(
            Dataset.id,
            Dataset.name,
            Dataset.quality_status,
            Dataset.record_count,
            Dataset.column_count,
        )
        .where(Dataset.lifecycle_status == "active", Dataset.id.in_(visible_ids))
        .order_by(Dataset.name)
    ).all()
    return {
        "datasets": [
            {
                "id": row.id,
                "name": row.name,
                "status": row.quality_status,
                "records": row.record_count,
                "columns": row.column_count,
            }
            for row in rows
        ],
        "rules": db.scalars(
            select(GovernanceQualityRule)
            .where(
                GovernanceQualityRule.dataset_id.is_(None)
                | GovernanceQualityRule.dataset_id.in_(visible_ids)
            )
            .order_by(GovernanceQualityRule.created_at.desc())
        ).all(),
        "source": "persisted catalogue status and ingestion findings",
        "runs": db.scalars(
            select(GovernanceQualityRun)
            .where(GovernanceQualityRun.dataset_id.in_(visible_ids))
            .order_by(GovernanceQualityRun.started_at.desc())
            .limit(100)
        ).all(),
        "quality_history": "APP validation history is available in the APP Validation workspace.",
    }


@router.get("/governance/data-quality/issues")
def quality_issues(
    actor: OnboardedActor,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    _require(actor, "governance:quality.manage")
    visible_ids = _visible_dataset_ids(db, actor)
    rows = db.execute(
        select(IngestionFinding, Dataset.name, UploadSession.original_filename)
        .outerjoin(DatasetVersion, DatasetVersion.id == IngestionFinding.dataset_version_id)
        .outerjoin(Dataset, Dataset.id == DatasetVersion.dataset_id)
        .outerjoin(UploadSession, UploadSession.id == IngestionFinding.upload_session_id)
        .where(
            Dataset.id.in_(visible_ids)
            | (
                (IngestionFinding.dataset_version_id.is_(None))
                & (UploadSession.uploader_id == actor.user.id)
                & ("datasets:upload" in actor.permissions)
            )
        )
        .order_by(IngestionFinding.created_at.desc())
        .limit(limit + offset)
    ).all()
    persisted_issues = db.execute(
        select(
            GovernanceQualityIssue,
            GovernanceQualityRun,
            GovernanceQualityRule,
            DatasetColumn,
            Dataset.name,
        )
        .join(GovernanceQualityRun, GovernanceQualityRun.id == GovernanceQualityIssue.run_id)
        .join(GovernanceQualityRule, GovernanceQualityRule.id == GovernanceQualityIssue.rule_id)
        .join(DatasetColumn, DatasetColumn.id == GovernanceQualityIssue.column_id)
        .join(Dataset, Dataset.id == GovernanceQualityRun.dataset_id)
        .where(Dataset.id.in_(visible_ids))
        .order_by(GovernanceQualityIssue.created_at.desc())
        .limit(limit + offset)
    ).all()
    items = [
        {
            "id": issue.id,
            "dataset": dataset_name or original_filename or "Unlinked upload",
            "code": issue.finding_code,
            "severity": issue.severity,
            "message": issue.message,
            "created_at": issue.created_at,
            "status": issue.status,
            "assigned_to": issue.assigned_to,
            "kind": "ingestion",
        }
        for issue, dataset_name, original_filename in rows
    ]
    items.extend(
        {
            "id": issue.id,
            "dataset": dataset_name,
            "code": issue.issue_code,
            "severity": "warning",
            "message": f"{rule.name}: {column.original_name} "
            f"({issue.affected_records if issue.affected_records is not None else 'at least one'} "
            "affected records)",
            "status": issue.status,
            "assigned_to": issue.assigned_to,
            "created_at": issue.created_at,
            "kind": "quality_rule",
        }
        for issue, run, rule, column, dataset_name in persisted_issues
    )
    items.sort(key=lambda item: item["created_at"], reverse=True)
    return {
        "items": items[offset : offset + limit],
        "limit": limit,
        "offset": offset,
    }


@router.post("/governance/data-quality/rules", status_code=201, response_model=QualityRuleResponse)
def create_quality_rule(
    payload: QualityRuleCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> GovernanceQualityRule:
    _require(actor, "governance:quality.manage")
    visible_ids = _visible_dataset_ids(db, actor)
    if payload.dataset_id and payload.dataset_id not in visible_ids:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "DATASET_ACCESS_DENIED",
                "message": "You cannot configure rules for this dataset.",
            },
        )
    rule = GovernanceQualityRule(**payload.model_dump(), created_by=actor.user.id)
    db.add(rule)
    record_event(
        db,
        request,
        "governance.quality_rule.created",
        "success",
        actor_user_id=actor.user.id,
        details={"rule_id": str(rule.id), "rule_type": rule.rule_type, "dimension": rule.dimension},
    )
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/governance/data-quality/validate", status_code=202)
def validate_dataset_quality(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    dataset_id: Annotated[UUID, Query()],
) -> dict[str, object]:
    _require(actor, "governance:quality.manage")
    visible_ids = _visible_dataset_ids(db, actor)
    if dataset_id not in visible_ids:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "DATASET_ACCESS_DENIED",
                "message": "You cannot validate this dataset.",
            },
        )
    job = db.scalar(
        select(GovernanceJobDefinition).where(
            GovernanceJobDefinition.code == f"quality-{dataset_id.hex}"
        )
    )
    if job is None:
        dataset = db.get(Dataset, dataset_id)
        job = GovernanceJobDefinition(
            code=f"quality-{dataset_id.hex}",
            name=f"Quality validation — {dataset.name if dataset else 'dataset'}",
            description="One-off dataset quality validation using stored catalogue profiles.",
            enabled=False,
            handler_key="quality_validation",
            dataset_id=dataset_id,
        )
        db.add(job)
        db.flush()
    run = _queue_job_run(db, job, actor.user.id)
    record_event(
        db,
        request,
        "governance.quality_validation.queued",
        "success",
        actor_user_id=actor.user.id,
        details={"dataset_id": str(dataset_id), "job_run_id": str(run.id)},
    )
    db.commit()
    return {"run_id": run.id, "status": run.status, "message": "Queued for the governance worker."}


@router.patch("/governance/data-quality/issues/{issue_id}")
def update_quality_issue(
    issue_id: UUID,
    payload: QualityIssueUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "governance:quality.manage")
    visible = _visible_dataset_ids(db, actor)
    if payload.kind == "ingestion":
        issue = db.get(IngestionFinding, issue_id)
        version = (
            db.get(DatasetVersion, issue.dataset_version_id)
            if issue and issue.dataset_version_id
            else None
        )
        owned_upload = (
            db.get(UploadSession, issue.upload_session_id)
            if issue and issue.upload_session_id and issue.dataset_version_id is None
            else None
        )
        can_access_issue = bool(
            (version and version.dataset_id in visible)
            or (
                owned_upload
                and owned_upload.uploader_id == actor.user.id
                and "datasets:upload" in actor.permissions
            )
        )
        if issue is None or not can_access_issue:
            raise HTTPException(
                status_code=404,
                detail={"code": "ISSUE_NOT_FOUND", "message": "Quality issue not found."},
            )
    else:
        issue = db.get(GovernanceQualityIssue, issue_id)
        if issue is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "ISSUE_NOT_FOUND", "message": "Quality issue not found."},
            )
        run = db.get(GovernanceQualityRun, issue.run_id)
        if run is None or run.dataset_id not in visible:
            raise HTTPException(
                status_code=404,
                detail={"code": "ISSUE_NOT_FOUND", "message": "Quality issue not found."},
            )
    assignee = db.get(User, payload.assigned_to) if payload.assigned_to else None
    if payload.assigned_to and (assignee is None or assignee.status != "active"):
        raise HTTPException(
            status_code=422,
            detail={"code": "ASSIGNEE_INVALID", "message": "Choose an active application user."},
        )
    if issue.status == "resolved" and payload.status == "open":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ISSUE_REOPEN_UNSUPPORTED",
                "message": "Resolved findings cannot be reopened; create a new validation run.",
            },
        )
    issue.assigned_to = payload.assigned_to
    issue.resolution_comment = payload.resolution_comment
    if payload.status == "resolved":
        issue.status = "resolved"
        issue.resolved_by = actor.user.id
        issue.resolved_at = datetime.now(UTC)
    record_event(
        db,
        request,
        "governance.quality_issue.updated",
        "success",
        actor_user_id=actor.user.id,
        details={
            "issue_id": str(issue.id),
            "kind": payload.kind,
            "status": issue.status,
            "assigned_to": str(issue.assigned_to) if issue.assigned_to else None,
        },
    )
    db.commit()
    return {
        "id": issue.id,
        "status": issue.status,
        "assigned_to": issue.assigned_to,
        "resolution_comment": issue.resolution_comment,
        "resolved_at": issue.resolved_at,
        "kind": payload.kind,
    }


@router.get("/governance/data-quality/runs", response_model=list[QualityRunResponse])
def quality_runs(
    actor: OnboardedActor,
    db: DbSession,
    dataset_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[GovernanceQualityRun]:
    _require(actor, "governance:quality.manage")
    visible = _visible_dataset_ids(db, actor)
    statement = select(GovernanceQualityRun).where(GovernanceQualityRun.dataset_id.in_(visible))
    if dataset_id:
        if dataset_id not in visible:
            raise HTTPException(
                status_code=404,
                detail={"code": "DATASET_NOT_FOUND", "message": "Dataset not found."},
            )
        statement = statement.where(GovernanceQualityRun.dataset_id == dataset_id)
    return list(
        db.scalars(statement.order_by(GovernanceQualityRun.started_at.desc()).limit(limit)).all()
    )


@router.get("/governance/data-dictionary")
def list_dictionary(
    actor: OnboardedActor,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=160),
) -> dict[str, object]:
    _require(actor, "governance:read")
    visible_ids = _visible_dataset_ids(db, actor)
    statement = (
        select(GovernanceDictionaryEntry)
        .where(
            GovernanceDictionaryEntry.dataset_id.is_(None)
            | GovernanceDictionaryEntry.dataset_id.in_(visible_ids)
        )
        .order_by(GovernanceDictionaryEntry.field_name)
        .offset(offset)
        .limit(limit)
    )
    if search:
        statement = statement.where(
            GovernanceDictionaryEntry.field_name.ilike(f"%{search}%")
            | GovernanceDictionaryEntry.display_name.ilike(f"%{search}%")
        )
    return {"items": db.scalars(statement).all(), "limit": limit, "offset": offset}


@router.post("/governance/data-dictionary", status_code=201, response_model=DictionaryEntryResponse)
def create_dictionary_entry(
    payload: DictionaryEntryCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> GovernanceDictionaryEntry:
    _require(actor, "governance:metadata.manage")
    visible_ids = _visible_dataset_ids(db, actor)
    if payload.dataset_id and payload.dataset_id not in visible_ids:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "DATASET_ACCESS_DENIED",
                "message": "You cannot describe this dataset.",
            },
        )
    entry = GovernanceDictionaryEntry(**payload.model_dump(), updated_by=actor.user.id)
    db.add(entry)
    db.flush()
    db.add(
        GovernanceDictionaryHistory(
            entry_id=entry.id,
            action="created",
            snapshot=_dictionary_snapshot(entry),
            actor_user_id=actor.user.id,
        )
    )
    record_event(
        db,
        request,
        "governance.dictionary.created",
        "success",
        actor_user_id=actor.user.id,
        details={"entry_id": str(entry.id), "field_name": entry.field_name},
    )
    db.commit()
    db.refresh(entry)
    return entry


@router.patch("/governance/data-dictionary/{entry_id}", response_model=DictionaryEntryResponse)
def update_dictionary_entry(
    entry_id: UUID,
    payload: DictionaryEntryUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> GovernanceDictionaryEntry:
    _require(actor, "governance:metadata.manage")
    entry = db.get(GovernanceDictionaryEntry, entry_id)
    if not entry:
        raise HTTPException(
            status_code=404,
            detail={"code": "METADATA_NOT_FOUND", "message": "Metadata entry not found."},
        )
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(entry, key, value)
    entry.updated_by = actor.user.id
    db.add(
        GovernanceDictionaryHistory(
            entry_id=entry.id,
            action="updated",
            snapshot=_dictionary_snapshot(entry),
            actor_user_id=actor.user.id,
        )
    )
    record_event(
        db,
        request,
        "governance.dictionary.updated",
        "success",
        actor_user_id=actor.user.id,
        details={"entry_id": str(entry.id), "changed_fields": sorted(changes)},
    )
    db.commit()
    db.refresh(entry)
    return entry


@router.get(
    "/governance/data-dictionary/{entry_id}/history",
    response_model=list[DictionaryHistoryResponse],
)
def dictionary_history(
    entry_id: UUID, actor: OnboardedActor, db: DbSession
) -> list[GovernanceDictionaryHistory]:
    _require(actor, "governance:read")
    entry = db.get(GovernanceDictionaryEntry, entry_id)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "METADATA_NOT_FOUND", "message": "Metadata entry not found."},
        )
    if entry.dataset_id and entry.dataset_id not in _visible_dataset_ids(db, actor):
        raise HTTPException(
            status_code=404,
            detail={"code": "METADATA_NOT_FOUND", "message": "Metadata entry not found."},
        )
    return list(
        db.scalars(
            select(GovernanceDictionaryHistory)
            .where(GovernanceDictionaryHistory.entry_id == entry_id)
            .order_by(GovernanceDictionaryHistory.created_at.desc())
        ).all()
    )


@router.get("/governance/integrations", response_model=list[SourceResponse])
def list_sources(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "governance:read")
    return [
        _source_response(row)
        for row in db.scalars(
            select(GovernanceDataSource).order_by(GovernanceDataSource.name)
        ).all()
    ]


@router.patch("/governance/integrations/{source_id}", response_model=SourceResponse)
def update_source(
    source_id: UUID,
    payload: SourceUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "governance:integrations.manage")
    source = db.get(GovernanceDataSource, source_id)
    if source is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "SOURCE_NOT_FOUND", "message": "Data source not found."},
        )
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(source, field, value)
    record_event(
        db,
        request,
        "governance.source.updated",
        "success",
        actor_user_id=actor.user.id,
        details={"source_id": str(source.id), "changed_fields": sorted(changes)},
    )
    db.commit()
    db.refresh(source)
    return _source_response(source)


@router.post("/governance/integrations", status_code=201, response_model=SourceResponse)
def create_source(
    payload: SourceCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "governance:integrations.manage")
    source = GovernanceDataSource(**payload.model_dump(), created_by=actor.user.id)
    db.add(source)
    record_event(
        db,
        request,
        "governance.source.registered",
        "success",
        actor_user_id=actor.user.id,
        details={
            "source_id": str(source.id),
            "source_type": source.source_type,
            "is_synthetic": source.is_synthetic,
        },
    )
    db.commit()
    db.refresh(source)
    return _source_response(source)


@router.post("/governance/integrations/{source_id}/test")
def test_source_connection(
    source_id: UUID,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
) -> dict[str, object]:
    _require(actor, "governance:integrations.manage")
    source = db.get(GovernanceDataSource, source_id)
    if not source:
        raise HTTPException(
            status_code=404,
            detail={"code": "SOURCE_NOT_FOUND", "message": "Data source not found."},
        )
    db.add(
        GovernanceIntegrationExecution(
            source_id=source.id,
            operation="test",
            status="unavailable",
            message="No connector is configured; no network request was attempted.",
            actor_user_id=actor.user.id,
        )
    )
    record_event(
        db,
        request,
        "governance.source.connection_test",
        "unavailable",
        actor_user_id=actor.user.id,
        details={"source_id": str(source.id), "reason": "adapter_unavailable"},
    )
    db.commit()
    return {
        "source_id": source.id,
        "status": "adapter_unavailable",
        "message": "No connector is configured for this source type. No connection was attempted.",
    }


@router.get(
    "/governance/integrations/{source_id}/history",
    response_model=list[IntegrationExecutionResponse],
)
def integration_history(
    source_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[GovernanceIntegrationExecution]:
    _require(actor, "governance:integrations.manage")
    if db.get(GovernanceDataSource, source_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "SOURCE_NOT_FOUND", "message": "Data source not found."},
        )
    return list(
        db.scalars(
            select(GovernanceIntegrationExecution)
            .where(GovernanceIntegrationExecution.source_id == source_id)
            .order_by(GovernanceIntegrationExecution.attempted_at.desc())
            .limit(limit)
        ).all()
    )


@router.post("/governance/integrations/{source_id}/sync")
def sync_source(
    source_id: UUID,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
) -> None:
    _require(actor, "governance:integrations.manage")
    source = db.get(GovernanceDataSource, source_id)
    if not source:
        raise HTTPException(
            status_code=404,
            detail={"code": "SOURCE_NOT_FOUND", "message": "Data source not found."},
        )
    db.add(
        GovernanceIntegrationExecution(
            source_id=source.id,
            operation="sync",
            status="unavailable",
            message="No connector is configured; synchronization was not attempted.",
            actor_user_id=actor.user.id,
        )
    )
    record_event(
        db,
        request,
        "governance.source.sync_requested",
        "unavailable",
        actor_user_id=actor.user.id,
        details={"source_id": str(source.id), "reason": "connector_not_configured"},
    )
    db.commit()
    raise HTTPException(
        status_code=409,
        detail={
            "code": "CONNECTOR_NOT_CONFIGURED",
            "message": "A connector and approved connection details are required before "
            "synchronisation.",
        },
    )


@router.get("/governance/jobs", response_model=list[JobDefinitionResponse])
def list_jobs(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "governance:read")
    heartbeat = db.scalar(select(func.max(GovernanceWorkerHeartbeat.last_seen_at)))
    runner_status = (
        "active"
        if heartbeat and heartbeat >= datetime.now(UTC) - timedelta(seconds=60)
        else "not_running"
    )
    return [
        {
            **{column.name: getattr(row, column.name) for column in row.__table__.columns},
            "runner_status": runner_status,
        }
        for row in db.scalars(
            select(GovernanceJobDefinition)
            .where(GovernanceJobDefinition.dataset_id.in_(_visible_dataset_ids(db, actor)))
            .order_by(GovernanceJobDefinition.name)
        ).all()
    ]


@router.post("/governance/jobs", status_code=201, response_model=JobDefinitionResponse)
def create_job(
    payload: JobDefinitionCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "governance:operations.manage")
    if payload.dataset_id not in _visible_dataset_ids(db, actor):
        raise HTTPException(
            status_code=404, detail={"code": "DATASET_NOT_FOUND", "message": "Dataset not found."}
        )
    if db.scalar(
        select(GovernanceJobDefinition.id).where(GovernanceJobDefinition.code == payload.code)
    ):
        raise HTTPException(
            status_code=409,
            detail={"code": "JOB_CODE_EXISTS", "message": "A job with this code already exists."},
        )
    now = datetime.now(UTC)
    job = GovernanceJobDefinition(
        **payload.model_dump(),
        handler_key="quality_validation",
        enabled=payload.interval_seconds is not None,
        schedule_expression=f"every {payload.interval_seconds}s"
        if payload.interval_seconds
        else None,
        next_run_at=now + timedelta(seconds=payload.interval_seconds)
        if payload.interval_seconds
        else None,
        created_by=actor.user.id,
    )
    db.add(job)
    record_event(
        db,
        request,
        "governance.job.created",
        "success",
        actor_user_id=actor.user.id,
        details={
            "job_code": job.code,
            "dataset_id": str(job.dataset_id),
            "scheduled": job.enabled,
            "synthetic": job.is_synthetic,
        },
    )
    db.commit()
    db.refresh(job)
    return {
        **{column.name: getattr(job, column.name) for column in job.__table__.columns},
        "runner_status": "not_running",
    }


@router.get("/governance/jobs/{job_id}/history", response_model=list[JobRunResponse])
def job_history(
    job_id: UUID, actor: OnboardedActor, db: DbSession, limit: int = Query(default=50, ge=1, le=200)
) -> list[GovernanceJobRun]:
    _require(actor, "governance:read")
    job = db.get(GovernanceJobDefinition, job_id)
    if not job or job.dataset_id not in _visible_dataset_ids(db, actor):
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": "Job definition not found."},
        )
    return list(
        db.scalars(
            select(GovernanceJobRun)
            .where(GovernanceJobRun.job_id == job_id)
            .order_by(GovernanceJobRun.created_at.desc())
            .limit(limit)
        ).all()
    )


@router.post("/governance/jobs/{job_id}/run", status_code=202)
def request_job_run(
    job_id: UUID,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    request: Request,
) -> dict[str, object]:
    _require(actor, "governance:operations.manage")
    job = db.get(GovernanceJobDefinition, job_id)
    if not job or job.dataset_id not in _visible_dataset_ids(db, actor):
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": "Job definition not found."},
        )
    run = _queue_job_run(db, job, actor.user.id)
    record_event(
        db,
        request,
        "governance.job.run_requested",
        "success",
        actor_user_id=actor.user.id,
        details={"job_id": str(job_id), "run_id": str(run.id)},
    )
    db.commit()
    return {"run_id": run.id, "status": "pending", "message": "Queued for the governance worker."}


@router.post("/governance/jobs/{job_id}/retry", status_code=202)
def retry_job(
    job_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "governance:operations.manage")
    job = db.get(GovernanceJobDefinition, job_id)
    if job is None or job.dataset_id not in _visible_dataset_ids(db, actor):
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": "Job definition not found."},
        )
    previous = db.scalar(
        select(GovernanceJobRun)
        .where(GovernanceJobRun.job_id == job.id)
        .order_by(GovernanceJobRun.created_at.desc())
        .limit(1)
    )
    if previous is None or previous.status != "failed" or previous.attempt >= job.max_attempts:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "RETRY_NOT_ELIGIBLE",
                "message": "Only a failed run below the configured attempt limit can be retried.",
            },
        )
    run = _queue_job_run(db, job, actor.user.id, attempt=previous.attempt + 1)
    record_event(
        db,
        request,
        "governance.job.retry_queued",
        "success",
        actor_user_id=actor.user.id,
        details={
            "job_id": str(job.id),
            "previous_run_id": str(previous.id),
            "run_id": str(run.id),
            "attempt": run.attempt,
        },
    )
    db.commit()
    return {"run_id": run.id, "status": run.status, "attempt": run.attempt}


@router.get("/governance/data-lineage/{entity_type}/{entity_id}")
def get_lineage(
    entity_type: str, entity_id: UUID, actor: OnboardedActor, db: DbSession
) -> dict[str, object]:
    _require(actor, "governance:read")
    if entity_type != "dataset":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "LINEAGE_ENTITY_UNSUPPORTED",
                "message": "Lineage is currently available for catalogue datasets.",
            },
        )
    dataset = db.get(Dataset, entity_id)
    if not dataset:
        raise HTTPException(
            status_code=404, detail={"code": "DATASET_NOT_FOUND", "message": "Dataset not found."}
        )
    from app.modules.catalogue.router import _permission_to_view_dataset

    if not _permission_to_view_dataset(actor, dataset, db):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_REQUIRED",
                "message": "You cannot view this dataset lineage.",
            },
        )
    nodes = db.scalars(
        select(DatasetLineageNode)
        .where(
            DatasetLineageNode.dataset_version_id.in_(
                select(DatasetVersion.id).where(DatasetVersion.dataset_id == entity_id)
            )
        )
        .order_by(DatasetLineageNode.created_at)
    ).all()
    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "nodes": nodes,
        "stages_not_yet_recorded": [
            "transformation",
            "indicator calculation",
            "forecast",
            "report generation",
        ],
    }


@router.get("/governance/data-lineage/search")
def search_lineage(
    actor: OnboardedActor,
    db: DbSession,
    search: str = Query(default="", max_length=160),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    _require(actor, "governance:read")
    visible = _visible_dataset_ids(db, actor)
    statement = select(Dataset.id, Dataset.name, Dataset.quality_status).where(
        Dataset.id.in_(visible)
    )
    if search:
        statement = statement.where(Dataset.name.ilike(f"%{search}%"))
    rows = db.execute(statement.order_by(Dataset.name).offset(offset).limit(limit)).all()
    return {
        "items": [
            {
                "entity_type": "dataset",
                "entity_id": row.id,
                "name": row.name,
                "quality_status": row.quality_status,
            }
            for row in rows
        ],
        "limit": limit,
        "offset": offset,
    }


@router.get("/governance/audit")
def audit_events(
    actor: OnboardedActor,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    event_code: str | None = Query(default=None, max_length=80),
) -> dict[str, object]:
    _require(actor, "audit:read")
    statement = (
        select(AuditEvent).order_by(AuditEvent.created_at.desc()).offset(offset).limit(limit)
    )
    if event_code:
        statement = statement.where(AuditEvent.event_code == event_code)
    return {"items": db.scalars(statement).all(), "limit": limit, "offset": offset}


@router.get("/governance/audit/summary")
def audit_summary(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "audit:read")
    total = db.scalar(select(func.count()).select_from(AuditEvent)) or 0
    recent = (
        db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.created_at >= func.now() - text("interval '7 days'"))
        )
        or 0
    )
    failures = (
        db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.outcome.in_(["denied", "failure", "unavailable"]))
        )
        or 0
    )
    return {"total_events": total, "last_7_days": recent, "denied_failed_or_unavailable": failures}


@router.get("/administration/health")
def administration_health(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "governance:read")
    settings = get_settings()
    heartbeat = db.scalar(select(func.max(GovernanceWorkerHeartbeat.last_seen_at)))
    worker_active = bool(heartbeat and heartbeat >= datetime.now(UTC) - timedelta(seconds=60))
    return {
        "api": {"status": "healthy", "environment": settings.environment},
        "database": {"status": database_status()},
        "background_jobs": {
            "status": "active" if worker_active else "not_running",
            "last_heartbeat": heartbeat,
        },
        "storage": {"status": _storage_health()},
        "scanner": {"status": MalwareScanner().health_status()},
    }


@router.get("/administration/metrics")
def administration_metrics(actor: OnboardedActor) -> dict[str, object]:
    _require(actor, "governance:read")
    return {
        "status": "not_configured",
        "message": "No infrastructure metrics provider is configured; CPU, memory and storage "
        "utilisation are not reported.",
    }


@router.get("/administration/backups")
def backups(actor: OnboardedActor) -> dict[str, object]:
    _require(actor, "governance:read")
    return {
        "status": "not_configured",
        "items": [],
        "message": "No backup provider is configured. No backup artifact has been verified "
        "by this application.",
    }


@router.get("/administration/backups/history")
def backup_history(actor: OnboardedActor) -> dict[str, object]:
    _require(actor, "governance:read")
    return {
        "status": "not_configured",
        "items": [],
        "message": "Backup history is not available because no provider is configured.",
    }


@router.post("/administration/backups/verify")
def verify_backup(actor: Annotated[Actor, Depends(onboarded_csrf_actor)]) -> None:
    _require(actor, "governance:operations.manage")
    raise HTTPException(
        status_code=409,
        detail={
            "code": "BACKUP_PROVIDER_NOT_CONFIGURED",
            "message": "No backup provider or artifact verification adapter is configured.",
        },
    )


@router.get("/administration/logs")
def administration_logs(actor: OnboardedActor) -> dict[str, object]:
    _require(actor, "governance:operations.manage")
    return {
        "status": "not_configured",
        "items": [],
        "message": "No application log provider is connected to this endpoint.",
    }


@router.get("/administration/recovery/readiness")
def recovery_readiness(actor: OnboardedActor) -> dict[str, object]:
    _require(actor, "governance:read")
    return {
        "status": "not_assessed",
        "rto": None,
        "rpo": None,
        "checks": [
            {"name": "backup_provider", "status": "not_configured"},
            {"name": "restore_test", "status": "not_recorded"},
        ],
        "message": "Recovery objectives and restore evidence require an organisation-approved "
        "plan and backup provider.",
    }


@router.get("/administration/operational-readiness")
def operational_readiness(actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "governance:read")
    db_status = database_status()
    heartbeat = db.scalar(select(func.max(GovernanceWorkerHeartbeat.last_seen_at)))
    worker_active = bool(heartbeat and heartbeat >= datetime.now(UTC) - timedelta(seconds=60))
    checks = [
        {
            "id": "database",
            "status": "pass" if db_status == "connected" else "fail",
            "evidence": f"database_status={db_status}",
        },
        {
            "id": "job_runner",
            "status": "pass" if worker_active else "blocked",
            "evidence": f"last_heartbeat={heartbeat.isoformat() if heartbeat else 'not recorded'}",
        },
        {
            "id": "integration_connectors",
            "status": "blocked",
            "evidence": "No external connector configured.",
        },
        {
            "id": "backup_restore",
            "status": "blocked",
            "evidence": "No backup provider or restore test recorded.",
        },
        {
            "id": "formal_approval",
            "status": "not_assessed",
            "evidence": "Requires organisational review.",
        },
    ]
    return {
        "status": "not_ready"
        if any(item["status"] in {"fail", "blocked"} for item in checks)
        else "review_required",
        "checks": checks,
        "compliance_claim": None,
    }


@router.post("/administration/operational-readiness/assess")
def assess_readiness(
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)], request: Request, db: DbSession
) -> dict[str, object]:
    _require(actor, "governance:operations.manage")
    db_status = database_status()
    record_event(
        db,
        request,
        "governance.readiness.assessed",
        "success",
        actor_user_id=actor.user.id,
        details={
            "database_status": db_status,
            "assessment_scope": "configured application evidence only",
        },
    )
    db.commit()
    return {
        "status": "not_ready",
        "database_status": db_status,
        "message": "Assessment recorded. Backup, connector and job-runner evidence is not "
        "configured; this is not a production approval.",
    }
