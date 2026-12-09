"""Secured APP validation routes over authorised catalogue dataset versions."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import tempfile
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import and_, false, func, or_, select, true
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import (
    FinancialYear,
    Notification,
    NotificationPreference,
    ReportingPeriod,
    Role,
    User,
    UserRole,
)
from app.modules.catalogue.models import (
    DataOwnerAssignment,
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetColumn,
    DatasetFile,
    DatasetVersion,
    DatasetWorksheet,
    FileScanResult,
    MappingTemplate,
    MappingTemplateField,
)
from app.modules.catalogue.services.mapping_service import is_summary_worksheet
from app.modules.catalogue.services.storage_service import StorageError, get_storage_service
from app.modules.catalogue.services.synthetic_test_service import (
    is_local_synthetic_test_submission,
)
from app.modules.performance.engine.calculations import decimal_value
from app.modules.performance.models import (
    AppFindingComment,
    AppFindingEvidence,
    AppFindingHistory,
    AppIngestionRun,
    AppPerformanceRecord,
    AppReconciliationComment,
    AppReconciliationDecision,
    AppReconciliationMeasure,
    AppSourceEvidence,
    AppValidationException,
    AppValidationFinding,
    AppValidationRule,
    AppValidationRuleResult,
    AppValidationRuleSet,
    AppValidationRun,
)
from app.modules.performance.schemas import (
    ExceptionDecisionInput,
    ExceptionRequestInput,
    FindingAssignmentInput,
    FindingCommentInput,
    FindingResolutionInput,
    ReconciliationCommentInput,
    ReconciliationDecisionInput,
    ValidationRuleSetVersionInput,
    ValidationRunRequest,
)
from app.modules.performance.services.app_ingestion_service import (
    mapping_configuration,
    process_app_sources,
)
from app.modules.performance.services.readiness_service import assess_readiness
from app.modules.performance.services.report_exports import build_excel_report, build_pdf_report
from app.services.audit import record_event

router = APIRouter(prefix="/performance", tags=["APP Performance"])


def _error(code: str, message: str, status_code: int = 422) -> HTTPException:
    return HTTPException(status_code, detail={"code": code, "message": message})


def _require(actor: Actor, *permissions: str) -> None:
    if any(permission not in actor.permissions for permission in permissions):
        raise _error("PERMISSION_DENIED", "You do not have access to this resource.", 403)


def _rule_set_response(db: Session, rule_set: AppValidationRuleSet) -> dict[str, object]:
    rules = db.scalars(
        select(AppValidationRule)
        .where(AppValidationRule.rule_set_id == rule_set.id)
        .order_by(AppValidationRule.rule_id)
    ).all()
    last_run = db.scalar(
        select(AppValidationRun)
        .where(AppValidationRun.rule_set_id == rule_set.id)
        .order_by(AppValidationRun.completed_at.desc())
        .limit(1)
    )
    last_results = (
        db.scalars(
            select(AppValidationRuleResult).where(
                AppValidationRuleResult.validation_run_id == last_run.id
            )
        ).all()
        if last_run
        else []
    )
    return {
        "id": rule_set.id,
        "code": rule_set.code,
        "name": rule_set.name,
        "description": rule_set.description,
        "applicable_dataset_type": rule_set.applicable_dataset_type,
        "version": rule_set.version,
        "status": rule_set.status,
        "effective_at": rule_set.effective_at,
        "last_executed_at": last_run.completed_at if last_run else None,
        "last_run_results": [
            {
                "rule_id": result.rule_id,
                "status": result.status,
                "finding_count": result.finding_count,
            }
            for result in last_results
        ],
        "rules": [
            {
                "rule_id": rule.rule_id,
                "name": rule.name,
                "description": rule.description,
                "dimension": rule.dimension,
                "severity": rule.severity,
                "scope": rule.scope,
                "applicable_fields": rule.applicable_fields,
                "evaluator_type": rule.evaluator_type,
                "parameters": rule.parameters,
                "tolerance": rule.tolerance,
                "enabled": rule.enabled,
                "publication_blocking": rule.publication_blocking,
            }
            for rule in rules
        ],
    }


def _engine_rule_snapshot(db: Session, rule_set: AppValidationRuleSet) -> list[dict[str, Any]]:
    rules = db.scalars(
        select(AppValidationRule)
        .where(AppValidationRule.rule_set_id == rule_set.id)
        .order_by(AppValidationRule.rule_id)
    ).all()
    return [
        {
            "id": rule.rule_id,
            "name": rule.name,
            "description": rule.description,
            "enabled": rule.enabled,
            "severity": rule.severity,
            "dimension": rule.dimension,
            "scope": rule.scope,
            "applicable_fields": rule.applicable_fields,
            "evaluator_type": rule.evaluator_type,
            "parameters": rule.parameters,
            "tolerance": rule.tolerance,
            "publication_blocking": rule.publication_blocking,
            "version": rule.version,
        }
        for rule in rules
    ]


@router.get("/rule-sets")
def list_validation_rule_sets(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "rulesets.read")
    rule_sets = db.scalars(
        select(AppValidationRuleSet)
        .where(AppValidationRuleSet.code == "APP-QPR")
        .order_by(AppValidationRuleSet.version.desc())
    ).all()
    return [_rule_set_response(db, rule_set) for rule_set in rule_sets]


@router.post("/rule-sets/{rule_set_id}/versions", status_code=status.HTTP_201_CREATED)
def create_validation_rule_set_version(
    rule_set_id: UUID,
    payload: ValidationRuleSetVersionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "rulesets.create")
    base = db.get(AppValidationRuleSet, rule_set_id)
    if base is None or base.code != "APP-QPR":
        raise _error("RULE_SET_NOT_FOUND", "The APP rule set could not be found.", 404)
    latest_version = (
        db.scalar(
            select(func.max(AppValidationRuleSet.version)).where(
                AppValidationRuleSet.code == base.code
            )
        )
        or 0
    )
    new_set = AppValidationRuleSet(
        code=base.code,
        name=payload.name.strip(),
        description=payload.description.strip(),
        version=latest_version + 1,
        applicable_dataset_type=base.applicable_dataset_type,
        status="draft",
        created_by=actor.user.id,
        updated_by=actor.user.id,
    )
    db.add(new_set)
    db.flush()
    source_rules = {
        rule.rule_id: rule
        for rule in db.scalars(
            select(AppValidationRule).where(AppValidationRule.rule_set_id == base.id)
        ).all()
    }
    for configured in payload.rules:
        source_rule = source_rules[configured.rule_id]
        db.add(
            AppValidationRule(
                rule_set_id=new_set.id,
                rule_id=configured.rule_id,
                name=configured.name.strip(),
                description=configured.description.strip(),
                dimension=configured.dimension,
                severity=configured.severity,
                scope=source_rule.scope,
                applicable_fields=source_rule.applicable_fields,
                evaluator_type=source_rule.evaluator_type,
                parameters=source_rule.parameters,
                tolerance=configured.tolerance,
                enabled=configured.enabled,
                publication_blocking=configured.publication_blocking,
                version=new_set.version,
                created_by=actor.user.id,
                updated_by=actor.user.id,
            )
        )
    record_event(
        db,
        request,
        "ruleset.version.created",
        "success",
        actor_user_id=actor.user.id,
        details={"rule_set_id": str(new_set.id), "version": new_set.version},
    )
    db.commit()
    db.refresh(new_set)
    return _rule_set_response(db, new_set)


@router.post("/rule-sets/{rule_set_id}/activate")
def activate_validation_rule_set(
    rule_set_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "rulesets.update")
    rule_set = db.get(AppValidationRuleSet, rule_set_id)
    if rule_set is None or rule_set.code != "APP-QPR":
        raise _error("RULE_SET_NOT_FOUND", "The APP rule set could not be found.", 404)
    if rule_set.status != "draft":
        raise _error("RULE_SET_NOT_DRAFT", "Only a draft rule-set version can be activated.", 409)
    for active in db.scalars(
        select(AppValidationRuleSet).where(
            AppValidationRuleSet.code == rule_set.code,
            AppValidationRuleSet.status == "active",
        )
    ).all():
        active.status = "retired"
        active.updated_by = actor.user.id
    rule_set.status = "active"
    rule_set.updated_by = actor.user.id
    rule_set.effective_at = datetime.now(UTC)
    record_event(
        db,
        request,
        "ruleset.version.activated",
        "success",
        actor_user_id=actor.user.id,
        details={"rule_set_id": str(rule_set.id), "version": rule_set.version},
    )
    db.commit()
    db.refresh(rule_set)
    return _rule_set_response(db, rule_set)


def _json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, float):
        return value if value == value and abs(value) != float("inf") else None
    if value is None or isinstance(value, (str, int, bool)):
        return value
    return str(value)


def _dataset_access(db: Session, actor: Actor, dataset: Dataset) -> bool:
    today = date.today()
    authorised = db.scalar(
        select(DatasetAuthorisation.id).where(
            DatasetAuthorisation.dataset_id == dataset.id,
            DatasetAuthorisation.purpose_id == dataset.permitted_purpose_id,
            DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
            DatasetAuthorisation.valid_from <= today,
            DatasetAuthorisation.valid_until >= today,
        )
    )
    if (
        not authorised
        or dataset.archived_at is not None
        or dataset.authorisation_status not in {"approved", "approved_with_conditions"}
    ):
        return False
    assignment = db.scalar(
        select(DataOwnerAssignment.id).where(
            DataOwnerAssignment.dataset_id == dataset.id,
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
    )
    grant = db.scalar(
        select(DatasetAccessGrant.id).where(
            DatasetAccessGrant.dataset_id == dataset.id,
            DatasetAccessGrant.user_id == actor.user.id,
            DatasetAccessGrant.purpose_id == dataset.permitted_purpose_id,
            DatasetAccessGrant.revoked_at.is_(None),
            DatasetAccessGrant.valid_from <= today,
            DatasetAccessGrant.valid_until >= today,
        )
    )
    workflow = (
        actor.user.id in {dataset.owner_user_id, dataset.created_by, dataset.steward_user_id}
        and "datasets:upload" in actor.permissions
    ) or (assignment is not None and "datasets:authorize" in actor.permissions)
    catalogue = "datasets:view_approved" in actor.permissions
    if dataset.sensitivity == "highly_restricted":
        return bool(grant) and (workflow or catalogue)
    return workflow or catalogue


def _eligible_source(
    db: Session, actor: Actor, version_id: UUID, *, expected_formats: set[str]
) -> tuple[DatasetVersion, Dataset, DatasetFile]:
    version = db.get(DatasetVersion, version_id)
    if version is None:
        raise _error("DATASET_VERSION_NOT_FOUND", "The dataset version could not be found.", 404)
    dataset = db.get(Dataset, version.dataset_id)
    if dataset is None or dataset.archived_at is not None:
        raise _error("DATASET_NOT_AVAILABLE", "The dataset is not available for processing.", 404)
    if not _dataset_access(db, actor, dataset):
        raise _error("DATASET_ACCESS_DENIED", "This dataset is not assigned to your account.", 403)

    authorisation = (
        db.get(DatasetAuthorisation, version.authorisation_id) if version.authorisation_id else None
    )
    today = date.today()
    if (
        not authorisation
        or authorisation.dataset_id != dataset.id
        or authorisation.status not in {"approved", "approved_with_conditions"}
        or authorisation.valid_from > today
        or authorisation.valid_until < today
        or dataset.authorisation_status not in {"approved", "approved_with_conditions"}
    ):
        raise _error(
            "DATASET_NOT_AUTHORISED", "A current Data Owner authorisation is required.", 409
        )

    dataset_file = db.scalar(
        select(DatasetFile).where(DatasetFile.dataset_version_id == version.id)
    )
    if dataset_file is None:
        raise _error("DATASET_SOURCE_NOT_FOUND", "The stored source file could not be found.", 404)
    if dataset_file.file_format.lower() not in expected_formats:
        raise _error(
            "SOURCE_FORMAT_UNSUPPORTED",
            "This source file format is not supported for this operation.",
            415,
        )
    if dataset_file.sha256 != version.sha256 or not dataset_file.storage_key:
        raise _error(
            "SOURCE_CHECKSUM_MISMATCH",
            "The stored source does not match its catalogue version.",
            409,
        )
    scan = db.scalar(
        select(FileScanResult)
        .where(FileScanResult.dataset_file_id == dataset_file.id)
        .order_by(FileScanResult.scanned_at.desc())
        .limit(1)
    )
    if scan is None or scan.status != "passed":
        raise _error(
            "SOURCE_SCAN_REQUIRED", "The latest malware scan must pass before processing.", 409
        )
    return version, dataset, dataset_file


def _read_source(
    dataset_file: DatasetFile, suffix: str
) -> tuple[tempfile.TemporaryDirectory, Path]:
    temporary = tempfile.TemporaryDirectory(prefix="chieta-app-")
    path = Path(temporary.name) / f"source{suffix}"
    try:
        with (
            get_storage_service().open(dataset_file.storage_key) as source,
            path.open("wb") as target,
        ):
            shutil.copyfileobj(source, target, length=1024 * 1024)
    except (OSError, StorageError) as exc:
        temporary.cleanup()
        raise _error(
            "SOURCE_STORAGE_UNAVAILABLE", "The stored source could not be opened.", 503
        ) from exc
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != dataset_file.sha256:
        temporary.cleanup()
        raise _error(
            "SOURCE_CHECKSUM_MISMATCH", "The stored source failed checksum verification.", 409
        )
    return temporary, path


def _financial_context(db: Session, version: DatasetVersion) -> dict[str, Any]:
    year = db.get(FinancialYear, version.financial_year_id) if version.financial_year_id else None
    period = (
        db.get(ReportingPeriod, version.reporting_period_id)
        if version.reporting_period_id
        else None
    )
    return {
        "financial_year": year.label if year else None,
        "reporting_period": period.code if period else None,
    }


def _decimal_field(value: object) -> Decimal | None:
    return decimal_value(value)


@router.get("/datasets")
def list_performance_datasets(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "app.validation.read")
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
    workflow_access: list[Any] = []
    if "datasets:upload" in actor.permissions:
        workflow_access.extend(
            [
                Dataset.owner_user_id == actor.user.id,
                Dataset.created_by == actor.user.id,
                Dataset.steward_user_id == actor.user.id,
            ]
        )
    if "datasets:authorize" in actor.permissions:
        workflow_access.append(
            select(DataOwnerAssignment.id)
            .where(
                DataOwnerAssignment.dataset_id == Dataset.id,
                DataOwnerAssignment.user_id == actor.user.id,
                DataOwnerAssignment.active.is_(True),
            )
            .exists()
        )
    can_use_workflow = or_(*workflow_access) if workflow_access else false()
    can_view_catalogue = true() if "datasets:view_approved" in actor.permissions else false()
    can_access = or_(can_use_workflow, can_view_catalogue)
    has_active_grant = (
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
    restricted_access = and_(
        Dataset.sensitivity == "highly_restricted", has_active_grant, can_access
    )
    ordinary_access = and_(Dataset.sensitivity != "highly_restricted", can_access)
    datasets = db.scalars(
        select(Dataset)
        .where(
            Dataset.archived_at.is_(None),
            Dataset.authorisation_status.in_(("approved", "approved_with_conditions")),
            authorised,
            or_(restricted_access, ordinary_access),
        )
        .order_by(Dataset.updated_at.desc())
        .limit(250)
    ).all()
    return [
        {
            "id": dataset.id,
            "name": dataset.name,
            "description": dataset.description,
            "sensitivity": dataset.sensitivity,
            "authorisation_status": dataset.authorisation_status,
            "lifecycle_status": dataset.lifecycle_status,
        }
        for dataset in datasets
    ]


@router.get("/reviewers")
def list_performance_reviewers(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "app.validation.assign")
    users = db.scalars(
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            User.status == "active",
            Role.code.in_({"performance_officer", "data_steward", "data_owner"}),
        )
        .distinct()
        .order_by(User.display_name)
    ).all()
    return [{"id": user.id, "display_name": user.display_name} for user in users]


def _finding_target(
    db: Session, actor: Actor, finding_id: UUID
) -> tuple[AppValidationFinding, AppValidationRun, Dataset]:
    finding = db.get(AppValidationFinding, finding_id)
    run = db.get(AppValidationRun, finding.validation_run_id) if finding else None
    dataset = db.get(Dataset, run.dataset_id) if run else None
    if finding is None or run is None or dataset is None or not _dataset_access(db, actor, dataset):
        raise _error(
            "VALIDATION_FINDING_NOT_FOUND", "The validation finding could not be found.", 404
        )
    return finding, run, dataset


def _assigned_owner(db: Session, actor: Actor, dataset: Dataset) -> bool:
    if dataset.owner_user_id == actor.user.id:
        return True
    return (
        db.scalar(
            select(DataOwnerAssignment.id).where(
                DataOwnerAssignment.dataset_id == dataset.id,
                DataOwnerAssignment.user_id == actor.user.id,
                DataOwnerAssignment.active.is_(True),
            )
        )
        is not None
    )


def _refresh_readiness(db: Session, run: AppValidationRun) -> str:
    findings = db.scalars(
        select(AppValidationFinding).where(AppValidationFinding.validation_run_id == run.id)
    ).all()
    measures = db.scalars(
        select(AppReconciliationMeasure).where(AppReconciliationMeasure.validation_run_id == run.id)
    ).all()
    decisions = db.scalars(
        select(AppReconciliationDecision)
        .join(
            AppReconciliationMeasure,
            AppReconciliationMeasure.id == AppReconciliationDecision.measure_id,
        )
        .where(AppReconciliationMeasure.validation_run_id == run.id)
        .order_by(AppReconciliationDecision.created_at.desc())
    ).all()
    latest_decision = {}
    for decision in decisions:
        latest_decision.setdefault(decision.measure_id, decision.decision)
    readiness_result = assess_readiness(
        [
            {
                "status": finding.status,
                "severity": finding.severity,
                "publication_blocking": finding.publication_blocking,
            }
            for finding in findings
        ],
        list((run.summary or {}).get("dependencies", [])),
        [
            {"status": measure.status, "decision": latest_decision.get(measure.id)}
            for measure in measures
        ],
    )
    readiness = str(readiness_result["readiness"])
    run.summary = {**(run.summary or {}), **readiness_result}
    version = db.get(DatasetVersion, run.dataset_version_id)
    if version:
        version.validation_status = {
            "READY": "passed",
            "REVIEW_REQUIRED": "review_required",
            "BLOCKED": "failed",
        }[readiness]
    return readiness


def _notify(db: Session, user_id: UUID | None, title: str, body: str, route_path: str) -> None:
    if user_id is None:
        return
    preference = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == user_id,
            NotificationPreference.category == "performance",
        )
    )
    if preference is None or preference.in_app_enabled:
        db.add(
            Notification(
                user_id=user_id,
                category="performance",
                title=title[:180],
                body=body[:1000],
                route=route_path[:300],
            )
        )


def _finding_history(
    db: Session,
    finding: AppValidationFinding,
    actor_id: UUID,
    action: str,
    previous_state: dict[str, object],
    new_state: dict[str, object],
) -> None:
    db.add(
        AppFindingHistory(
            finding_id=finding.id,
            actor_id=actor_id,
            action=action,
            previous_state=_json_safe(previous_state),
            new_state=_json_safe(new_state),
        )
    )


@router.post("/dataset-versions/{dataset_version_id}/validate", status_code=status.HTTP_201_CREATED)
def run_validation(
    dataset_version_id: UUID,
    payload: ValidationRunRequest,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(
        actor,
        "app.ingest",
        "app.validation.run",
        "app.validation.read",
        "app.records.read",
        "app.evidence.read",
        "rulesets.read",
    )
    if payload.dry_run:
        _require(actor, "rulesets.test")
    version, dataset, dataset_file = _eligible_source(
        db, actor, dataset_version_id, expected_formats={"xlsx", "xlsm"}
    )
    if payload.rule_set_id:
        rule_set = db.get(AppValidationRuleSet, payload.rule_set_id)
        if rule_set is None or rule_set.code != "APP-QPR":
            raise _error("RULE_SET_NOT_FOUND", "The APP rule set could not be found.", 404)
    else:
        rule_set = db.scalar(
            select(AppValidationRuleSet)
            .where(
                AppValidationRuleSet.code == "APP-QPR",
                AppValidationRuleSet.status == "active",
            )
            .order_by(AppValidationRuleSet.version.desc())
            .limit(1)
        )
    if rule_set is None:
        raise _error("APP_RULE_SET_UNAVAILABLE", "No active APP rule set is configured.", 503)
    if rule_set.status != "active" and not payload.dry_run:
        raise _error("RULE_SET_NOT_ACTIVE", "Validation runs can use only an active rule set.", 409)
    configured_rules = _engine_rule_snapshot(db, rule_set)
    if len(configured_rules) != 8:
        raise _error("APP_RULE_SET_INCOMPLETE", "The selected APP rule set is incomplete.", 409)
    if not version.mapping_template_id:
        raise _error(
            "APP_MAPPING_REQUIRED", "Confirm an APP mapping template before processing.", 409
        )
    template = db.get(MappingTemplate, version.mapping_template_id)
    if (
        not template
        or not template.active
        or template.category.casefold() not in {"performance", "app", "app_qpr"}
        or version.mapping_template_version != template.version
    ):
        raise _error(
            "APP_MAPPING_VERSION_UNAVAILABLE",
            "The versioned APP mapping template is unavailable or has changed.",
            409,
        )
    template_fields = list(
        db.scalars(
            select(MappingTemplateField)
            .where(MappingTemplateField.template_id == template.id)
            .order_by(MappingTemplateField.position)
        ).all()
    )
    if not template_fields:
        raise _error(
            "APP_MAPPING_REQUIRED", "The APP mapping template has no configured fields.", 409
        )
    selected_worksheets = list(
        db.scalars(
            select(DatasetWorksheet)
            .join(DatasetFile, DatasetFile.id == DatasetWorksheet.dataset_file_id)
            .where(DatasetFile.id == dataset_file.id, DatasetWorksheet.selected.is_(True))
            .order_by(DatasetWorksheet.sheet_index)
        ).all()
    )
    selected_sheets = [sheet.sheet_name for sheet in selected_worksheets]
    if not selected_sheets:
        raise _error(
            "APP_WORKSHEETS_REQUIRED", "Select the summary and programme worksheets first.", 409
        )

    context = _financial_context(db, version)
    source_mapping_rows = db.execute(
        select(
            DatasetColumn.original_name,
            DatasetColumn.canonical_field_name,
            DatasetWorksheet.sheet_name,
        )
        .join(DatasetWorksheet, DatasetWorksheet.id == DatasetColumn.worksheet_id)
        .where(
            DatasetColumn.dataset_version_id == version.id,
            DatasetColumn.canonical_field_name.is_not(None),
        )
    ).all()
    source_mappings = [
        {"source_column": source_name, "canonical_field": canonical_field}
        for source_name, canonical_field, worksheet_name in source_mapping_rows
        if not is_summary_worksheet(str(worksheet_name))
    ]
    mapping = mapping_configuration(
        template_fields,
        selected_sheets,
        str(context.get("reporting_period") or "Q2"),
        source_mappings=source_mappings,
        worksheets=selected_worksheets,
        columns=list(
            db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_version_id == version.id))
        ),
    )
    workbook_temporary, workbook_path = _read_source(dataset_file, ".xlsx")
    narrative_temporary = None
    try:
        narrative_path = None
        narrative_version = None
        if payload.narrative_dataset_version_id:
            narrative_version, _narrative_dataset, narrative_file = _eligible_source(
                db,
                actor,
                payload.narrative_dataset_version_id,
                expected_formats={"docx"},
            )
            narrative_temporary, narrative_path = _read_source(narrative_file, ".docx")
        reference_version = None
        reference_hash = ""
        reference_data_origin = "UNCLASSIFIED"
        expected_indicators: set[str] | None = None
        if payload.reference_dataset_version_id:
            reference_version, _reference_dataset, reference_file = _eligible_source(
                db,
                actor,
                payload.reference_dataset_version_id,
                expected_formats={"xlsx", "xlsm"},
            )
            reference_hash = str(reference_version.sha256)
            reference_temporary, reference_path = _read_source(reference_file, ".xlsx")
            try:
                from app.modules.performance.engine.workbook_parser import parse_workbook

                reference_data = parse_workbook(reference_path)
                reference_data_origin = str(
                    reference_data.get("metadata", {}).get("data_origin", "UNCLASSIFIED")
                )
                expected_indicators = {
                    str(record["indicator_id"])
                    for record in reference_data["records"]
                    if record.get("indicator_id")
                }
            finally:
                reference_temporary.cleanup()

        processing_started = datetime.now(UTC)
        result = process_app_sources(
            workbook_path,
            mapping=mapping,
            narrative_path=narrative_path,
            reference_indicators=expected_indicators,
            context=context,
            rules=configured_rules,
        )
        parsed = result["records"]
        origin = str(result["summary"].get("data_origin", "UNCLASSIFIED"))
        source_authorisation = (
            db.get(DatasetAuthorisation, version.authorisation_id)
            if version.authorisation_id
            else None
        )
        is_registered_synthetic_source = bool(
            source_authorisation
            and is_local_synthetic_test_submission(
                dataset_file.sha256, source_authorisation.conditions
            )
        )
        if is_registered_synthetic_source:
            # The workbook may not carry an internal Source Metadata sheet.
            # Its exact local SHA-256 registration plus the persisted synthetic
            # submission marker provide the trusted development provenance.
            origin = "SYNTHETIC"
            result["summary"]["data_origin"] = origin
            workbook_metadata = result.get("workbook_metadata")
            if isinstance(workbook_metadata, dict):
                workbook_metadata["data_origin"] = origin
            for collection_name in ("records", "findings", "source_evidence", "measures"):
                collection = result.get(collection_name, [])
                if isinstance(collection, list):
                    for item in collection:
                        if isinstance(item, dict):
                            item["data_origin"] = origin
        used_origins = [origin]
        if narrative_version:
            used_origins.append(
                str(result.get("narrative_metadata", {}).get("data_origin", "UNCLASSIFIED"))
            )
        if reference_version:
            used_origins.append(reference_data_origin)
        if template.code == "app_development" and any(
            source_origin != "SYNTHETIC" for source_origin in used_origins
        ):
            raise _error(
                "DEVELOPMENT_MAPPING_SYNTHETIC_ONLY",
                "The development APP mapping requires every source to be explicitly marked "
                "synthetic.",
                409,
            )
        if "SYNTHETIC" in used_origins and len(set(used_origins)) > 1:
            raise _error(
                "MIXED_DATA_ORIGINS",
                "Synthetic and non-synthetic sources cannot be combined in one validation run.",
                409,
            )
        if not parsed:
            raise _error(
                "APP_NO_RECORDS", "The selected worksheets did not produce APP records.", 422
            )

        processing_completed = datetime.now(UTC)
        source_hash = dataset_file.sha256
        narrative_hash = ""
        if payload.narrative_dataset_version_id and narrative_version:
            narrative_hash = str(narrative_version.sha256)
        dependency_status = [
            {
                "name": "Performance narrative",
                "required": True,
                "status": "available" if narrative_version else "missing",
            },
            {
                "name": "Indicator register",
                "required": True,
                "status": "available" if reference_version else "missing",
            },
        ]
        result["summary"]["dependencies"] = dependency_status
        result["summary"].update(
            {
                "dataset_name": dataset.name,
                "dataset_version": version.version_number,
                "financial_year": context.get("financial_year"),
                "reporting_period": context.get("reporting_period"),
            }
        )
        result["summary"].update(
            assess_readiness(result["findings"], dependency_status, result["measures"])
        )
        if payload.dry_run:
            return {
                "preview": True,
                "rule_set_id": rule_set.id,
                "rule_set_name": rule_set.name,
                "rule_set_version": rule_set.version,
                "summary": _json_safe(result["summary"]),
                "rule_results": _json_safe(result["rule_results"]),
                "findings": _json_safe(result["findings"]),
                "measures": _json_safe(result["measures"]),
                "elapsed_ms": int(
                    (processing_completed - processing_started).total_seconds() * 1000
                ),
            }
        fingerprint_material = (
            f"{source_hash}:{narrative_hash}:{reference_hash}:{template.id}:{template.version}:"
            f"{rule_set.id}:{rule_set.version}:"
            f"{json.dumps(_json_safe(configured_rules), sort_keys=True)}"
        )
        fingerprint = hashlib.sha256(fingerprint_material.encode()).hexdigest()
        ingestion = AppIngestionRun(
            id=uuid4(),
            dataset_id=dataset.id,
            dataset_version_id=version.id,
            source_sha256=source_hash,
            mapping_template_id=template.id,
            mapping_template_version=template.version,
            triggered_by=actor.user.id,
            data_origin=origin,
            metadata_json=_json_safe(result.get("summary", {})),
        )
        db.add(ingestion)
        validation = AppValidationRun(
            id=uuid4(),
            ingestion_run_id=ingestion.id,
            dataset_id=dataset.id,
            dataset_version_id=version.id,
            narrative_dataset_version_id=narrative_version.id if narrative_version else None,
            reference_dataset_version_id=reference_version.id if reference_version else None,
            rule_set_id=rule_set.id,
            triggered_by=actor.user.id,
            rule_set_name=rule_set.code,
            rule_set_version=rule_set.version,
            rules_snapshot=_json_safe(configured_rules),
            context_snapshot=_json_safe(context),
            status="completed",
            content_fingerprint=fingerprint,
            summary=_json_safe(result["summary"]),
            started_at=processing_started,
            completed_at=processing_completed,
            duration_ms=int((processing_completed - processing_started).total_seconds() * 1000),
        )
        db.add(validation)
        # Persist the ingestion and validation parent rows before queuing their
        # child records. The explicit flush preserves the FK order with the
        # PostgreSQL schema used in development and production.
        db.flush()
        readiness = str(result["summary"].get("readiness", "REVIEW_REQUIRED"))
        version.validation_status = {
            "READY": "passed",
            "REVIEW_REQUIRED": "review_required",
            "BLOCKED": "failed",
        }.get(readiness, "review_required")

        source_row_records: dict[tuple[int, int], AppPerformanceRecord] = {}
        for record in parsed:
            calculation = record.get("calculation", {})
            period = str(context.get("reporting_period") or "Q2").upper()
            period_target = record.get(f"{period.lower()}_target")
            period_actual = record.get(f"{period.lower()}_actual")
            source = record.get("source", {})
            persisted = AppPerformanceRecord(
                id=uuid4(),
                ingestion_run_id=ingestion.id,
                source_dataset_version_id=version.id,
                indicator_id=str(record.get("indicator_id"))
                if record.get("indicator_id")
                else None,
                indicator_name=str(record.get("indicator_name"))
                if record.get("indicator_name")
                else None,
                programme=str(record.get("programme")) if record.get("programme") else None,
                category=str(record.get("category")) if record.get("category") else None,
                financial_year=context.get("financial_year"),
                reporting_period=context.get("reporting_period"),
                unit_of_measure=str(record.get("unit")) if record.get("unit") else None,
                calculation_method=str(record.get("calculation_method"))
                if record.get("calculation_method")
                else None,
                annual_target=_decimal_field(record.get("annual_target")),
                period_target=_decimal_field(period_target),
                period_actual=_decimal_field(period_actual),
                cumulative_actual=_decimal_field(
                    record.get("reported_cumulative_actual", record.get("cumulative_actual"))
                ),
                baseline_value=_decimal_field(record.get("baseline_value")),
                reported_variance=_decimal_field(record.get("reported_variance")),
                calculated_variance=_decimal_field(calculation.get("calculated_variance")),
                reported_achievement_percentage=_decimal_field(
                    record.get("reported_achievement_percentage")
                ),
                calculated_achievement_percentage=_decimal_field(
                    calculation.get("calculated_achievement_percentage")
                ),
                reported_status=str(record.get("reported_status"))
                if record.get("reported_status")
                else None,
                calculated_status=None,
                calculation_state=str(calculation.get("state", "missing")),
                validation_status="passed",
                worksheet_name=str(source.get("worksheet_name", "")),
                worksheet_index=int(source.get("worksheet_index", 0)),
                source_row_number=int(source.get("row_number", 0)),
                data_origin=origin,
                source_values=_json_safe(record),
            )
            db.add(persisted)
            source_row_records[(persisted.worksheet_index, persisted.source_row_number)] = persisted

        evidence_by_address: dict[tuple[str, int, str], UUID] = {}
        for evidence in result.get("source_evidence", []):
            row_number = int(evidence.get("row_number", 0))
            worksheet_index = int(evidence.get("worksheet_index", 0))
            record = source_row_records.get((worksheet_index, row_number))
            persisted_evidence = AppSourceEvidence(
                id=uuid4(),
                ingestion_run_id=ingestion.id,
                performance_record_id=record.id if record else None,
                dataset_id=dataset.id,
                dataset_version_id=version.id,
                original_filename=dataset_file.original_filename,
                file_checksum=source_hash,
                worksheet_name=str(evidence.get("worksheet_name", "")),
                worksheet_index=worksheet_index,
                field_name=str(evidence.get("field")) if evidence.get("field") else None,
                cell_address=str(evidence.get("cell_address", "A1")),
                row_number=row_number,
                column_number=int(evidence.get("column_number", 1)),
                original_value=_json_safe(evidence.get("original_value")),
                original_formula=str(evidence.get("original_formula"))
                if evidence.get("original_formula")
                else None,
                parsed_value=_json_safe(evidence.get("parsed_value")),
                transformation_method=str(evidence.get("transformation_method", "header mapping")),
                mapping_template_version=template.version,
                formula_state=str(evidence.get("formula_state"))
                if evidence.get("formula_state")
                else None,
                data_origin=origin,
            )
            db.add(persisted_evidence)
            evidence_by_address[
                (str(evidence.get("worksheet_name")), row_number, str(evidence.get("cell_address")))
            ] = persisted_evidence.id

        record_by_key = {
            (
                str(record.get("indicator_id") or ""),
                str(record.get("source", {}).get("worksheet_name", "")),
                int(record.get("source", {}).get("row_number", 0)),
            ): source_row_records.get(
                (
                    int(record.get("source", {}).get("worksheet_index", 0)),
                    int(record.get("source", {}).get("row_number", 0)),
                )
            )
            for record in parsed
        }
        for rule_result in result["rule_results"]:
            db.add(
                AppValidationRuleResult(
                    validation_run_id=validation.id,
                    rule_id=str(rule_result["rule_id"]),
                    status=str(rule_result["status"]),
                    finding_count=int(rule_result["finding_count"]),
                    details=_json_safe(rule_result),
                )
            )

        for finding in result["findings"]:
            source = finding.get("source") or {}
            fingerprint_material = json.dumps(
                _json_safe(
                    {
                        "rule_id": finding.get("rule_id"),
                        "discrepancy_id": finding.get("discrepancy_id"),
                        "indicator_id": finding.get("indicator_id"),
                        "source": source,
                        "evidence": finding.get("evidence"),
                    }
                ),
                sort_keys=True,
            )
            finding_fingerprint = hashlib.sha256(fingerprint_material.encode()).hexdigest()
            persisted_finding = AppValidationFinding(
                id=uuid4(),
                validation_run_id=validation.id,
                rule_id=str(finding["rule_id"]),
                discrepancy_id=str(finding["discrepancy_id"]),
                severity=str(finding["severity"]),
                dimension=str(finding["dimension"]),
                description=str(finding["description"]),
                programme=str(finding.get("programme")) if finding.get("programme") else None,
                indicator_id=str(finding.get("indicator_id"))
                if finding.get("indicator_id")
                else None,
                recommended_action=str(finding.get("recommended_action", "Review the source.")),
                status=str(finding.get("status", "OPEN")),
                publication_blocking=bool(finding.get("publication_blocking")),
                data_origin=origin,
                details=_json_safe(finding),
                fingerprint=finding_fingerprint,
            )
            db.add(persisted_finding)
            for item in finding.get("evidence", []):
                address = evidence_by_address.get(
                    (
                        str(item.get("worksheet_name", "")),
                        int(item.get("row_number", 0)),
                        str(item.get("cell_address", "")),
                    )
                )
                db.add(
                    AppFindingEvidence(
                        finding_id=persisted_finding.id,
                        source_evidence_id=address,
                        evidence=_json_safe(item),
                    )
                )
            matched = record_by_key.get(
                (
                    str(finding.get("indicator_id") or ""),
                    str(source.get("worksheet_name", "")),
                    int(source.get("row_number", 0)),
                )
            )
            if matched:
                matched.validation_status = (
                    "blocked" if finding.get("severity") == "CRITICAL" else "review_required"
                )

        for measure in result["measures"]:
            db.add(
                AppReconciliationMeasure(
                    validation_run_id=validation.id,
                    measure=str(measure["measure"]),
                    programme=str(measure.get("programme")) if measure.get("programme") else None,
                    source_a=_decimal_field(measure.get("source_a")),
                    source_b=_decimal_field(measure.get("source_b")),
                    source_c=str(measure.get("source_c")) if measure.get("source_c") else None,
                    difference=_decimal_field(measure.get("difference")),
                    unit=str(measure.get("unit")) if measure.get("unit") else None,
                    status=str(measure["status"]),
                    source_evidence=_json_safe(measure.get("source_evidence")),
                    data_origin=origin,
                )
            )

        record_event(
            db,
            request,
            "app.validation.run",
            "success",
            actor_user_id=actor.user.id,
            details={
                "dataset_id": str(dataset.id),
                "dataset_version_id": str(version.id),
                "validation_run_id": str(validation.id),
                "finding_count": int(result["summary"].get("finding_count", 0)),
                "data_origin": origin,
            },
        )
        record_event(
            db,
            request,
            "app.readiness.changed",
            "success",
            actor_user_id=actor.user.id,
            details={"dataset_version_id": str(version.id), "readiness": readiness},
        )
        if int(result["summary"].get("finding_count", 0)):
            _notify(
                db,
                dataset.owner_user_id,
                "APP validation completed",
                "An APP validation run completed and findings are ready for review.",
                f"/performance/validation-runs/{validation.id}",
            )
        db.commit()
        return {
            "id": validation.id,
            "ingestion_run_id": ingestion.id,
            "validation_run_id": validation.id,
            "dataset_id": dataset.id,
            "dataset_version_id": version.id,
            "dataset_version_number": version.version_number,
            "source_sha256": source_hash,
            "rule_set_version": rule_set.version,
            "summary": _json_safe(result["summary"]),
            "rule_results": _json_safe(result["rule_results"]),
            "findings": _json_safe(result["findings"]),
            "measures": _json_safe(result["measures"]),
            "records": _json_safe(result["records"]),
        }
    except (OSError, InvalidFileException, zipfile.BadZipFile, ValueError, KeyError) as exc:
        db.rollback()
        raise _error(
            "APP_SOURCE_PROCESSING_FAILED", "The APP source could not be processed.", 422
        ) from exc
    except Exception:
        db.rollback()
        raise
    finally:
        workbook_temporary.cleanup()
        if narrative_temporary:
            narrative_temporary.cleanup()


@router.get("/datasets/{dataset_id}/validation-runs")
def list_validation_runs(
    dataset_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
) -> list[dict[str, object]]:
    _require(actor, "app.validation.read")
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or not _dataset_access(db, actor, dataset):
        raise _error("DATASET_NOT_FOUND", "The dataset could not be found.", 404)
    runs = db.scalars(
        select(AppValidationRun)
        .where(AppValidationRun.dataset_id == dataset_id)
        .order_by(AppValidationRun.created_at.desc())
        .limit(100)
    ).all()
    versions = db.scalars(
        select(DatasetVersion).where(
            DatasetVersion.id.in_({run.dataset_version_id for run in runs})
        )
    ).all()
    versions_by_id = {version.id: version for version in versions}
    return [
        {
            "id": run.id,
            "dataset_version_id": run.dataset_version_id,
            "dataset_version_number": versions_by_id[run.dataset_version_id].version_number
            if run.dataset_version_id in versions_by_id
            else None,
            "narrative_dataset_version_id": run.narrative_dataset_version_id,
            "reference_dataset_version_id": run.reference_dataset_version_id,
            "rule_set_name": run.rule_set_name,
            "rule_set_version": run.rule_set_version,
            "status": run.status,
            "summary": run.summary,
            "created_at": run.created_at,
        }
        for run in runs
    ]


@router.get("/datasets/{dataset_id}/reconciliation-measures")
def list_reconciliation_measures(
    dataset_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
    validation_run_id: UUID | None = None,
    measure_status: Literal["all", "matched", "unreconciled"] = "all",
    comparison_type: Literal[
        "summary_rows", "indicator_narrative", "summary_rows_narrative", "current_previous"
    ] = "summary_rows",
    programme: str | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, object]:
    _require(actor, "reconciliation.read")
    if limit < 1 or limit > 250 or offset < 0:
        raise _error("INVALID_PAGE", "Use a page size from 1 to 250 and a non-negative offset.")
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or not _dataset_access(db, actor, dataset):
        raise _error("DATASET_NOT_FOUND", "The dataset could not be found.", 404)
    run = (
        db.get(AppValidationRun, validation_run_id)
        if validation_run_id
        else db.scalar(
            select(AppValidationRun)
            .where(AppValidationRun.dataset_id == dataset_id)
            .order_by(AppValidationRun.created_at.desc())
            .limit(1)
        )
    )
    if validation_run_id and (run is None or run.dataset_id != dataset_id):
        raise _error("VALIDATION_RUN_NOT_FOUND", "The validation run could not be found.", 404)

    previous_version_available = False
    if comparison_type == "current_previous":
        if run is None:
            return {
                "items": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
                "summary": {
                    "measure_count": 0,
                    "matched_count": 0,
                    "unreconciled_count": 0,
                    "definition_confirmation_count": 0,
                },
                "charts": {
                    "source_comparison": [],
                    "status_distribution": [],
                    "discrepancies_by_programme": [],
                    "discrepancies_by_dimension": [],
                },
                "comparison_type": comparison_type,
                "previous_version_available": False,
                "available_programmes": [],
            }
        previous_run = db.scalar(
            select(AppValidationRun)
            .where(
                AppValidationRun.dataset_id == dataset_id,
                AppValidationRun.id != run.id,
                AppValidationRun.dataset_version_id != run.dataset_version_id,
                AppValidationRun.created_at < run.created_at,
            )
            .order_by(AppValidationRun.created_at.desc())
            .limit(1)
        )
        previous_version_available = previous_run is not None
        previous_dataset_version = (
            db.get(DatasetVersion, previous_run.dataset_version_id) if previous_run else None
        )
        current_dataset_version = db.get(DatasetVersion, run.dataset_version_id)
        previous_version_number = (
            previous_dataset_version.version_number if previous_dataset_version else "unavailable"
        )
        current_version_number = (
            current_dataset_version.version_number if current_dataset_version else "unavailable"
        )
        previous_measures = (
            db.scalars(
                select(AppReconciliationMeasure).where(
                    AppReconciliationMeasure.validation_run_id == previous_run.id
                )
            ).all()
            if previous_run
            else []
        )
        current_measures = db.scalars(
            select(AppReconciliationMeasure).where(
                AppReconciliationMeasure.validation_run_id == run.id
            )
        ).all()
        previous_by_key = {
            (measure.measure, measure.programme): measure for measure in previous_measures
        }
        rows = []
        for current in current_measures:
            previous = previous_by_key.get((current.measure, current.programme))
            if previous is None or current.source_b is None or previous.source_b is None:
                continue
            difference = current.source_b - previous.source_b
            rows.append(
                {
                    "id": current.id,
                    "validation_run_id": run.id,
                    "dataset_version_id": run.dataset_version_id,
                    "run_created_at": run.created_at,
                    "measure": current.measure,
                    "programme": current.programme,
                    "source_a": previous.source_b,
                    "source_b": current.source_b,
                    "source_c": None,
                    "difference": difference,
                    "unit": current.unit,
                    "status": "matched" if difference == 0 else "unreconciled",
                    "source_evidence": {
                        "source_a_label": f"Previous dataset version v{previous_version_number}",
                        "source_b_label": f"Current dataset version v{current_version_number}",
                        "previous_validation_run_id": str(previous_run.id),
                        "calculation_methodology": (
                            "Difference between recalculated values in consecutive "
                            "dataset versions."
                        ),
                        "previous_evidence": previous.source_evidence,
                        "current_evidence": current.source_evidence,
                    },
                    "data_origin": current.data_origin,
                    "decisions": [],
                }
            )
        if comparison_type == "summary_rows_narrative":
            rows.extend(_stored_reconciliation_rows(db, run, "all", programme, search))
        if programme:
            rows = [item for item in rows if item.get("programme") == programme]
        if search:
            term = search.casefold()
            rows = [
                item
                for item in rows
                if term in str(item.get("measure", "")).casefold()
                or term in str(item.get("programme", "")).casefold()
            ]
        if measure_status != "all":
            rows = [item for item in rows if item["status"] == measure_status]
        total = len(rows)
        all_rows = rows
        page_rows = rows[offset : offset + limit]
    else:
        if run is None:
            all_rows = []
            page_rows = []
            total = 0
        else:
            measure_filter = (
                "all" if comparison_type == "summary_rows_narrative" else comparison_type
            )
            all_rows = _stored_reconciliation_rows(db, run, measure_filter, programme, search)
            if measure_status != "all":
                all_rows = [item for item in all_rows if item["status"] == measure_status]
            total = len(all_rows)
            page_rows = all_rows[offset : offset + limit]

    measure_ids = [item["id"] for item in page_rows]
    decisions = (
        db.scalars(
            select(AppReconciliationDecision)
            .where(AppReconciliationDecision.measure_id.in_(measure_ids))
            .order_by(AppReconciliationDecision.created_at)
        ).all()
        if measure_ids
        else []
    )
    decisions_by_measure: dict[UUID, list[dict[str, object]]] = {}
    for decision in decisions:
        decisions_by_measure.setdefault(decision.measure_id, []).append(
            {
                "id": decision.id,
                "decision": decision.decision,
                "rationale": decision.rationale,
                "decided_by": decision.decided_by,
                "created_at": decision.created_at,
            }
        )
    comments = (
        db.scalars(
            select(AppReconciliationComment)
            .where(AppReconciliationComment.measure_id.in_(measure_ids))
            .order_by(AppReconciliationComment.created_at)
        ).all()
        if measure_ids
        else []
    )
    comments_by_measure: dict[UUID, list[dict[str, object]]] = {}
    for comment in comments:
        author = db.get(User, comment.author_id)
        comments_by_measure.setdefault(comment.measure_id, []).append(
            {
                "id": comment.id,
                "author_id": comment.author_id,
                "author_name": author.display_name if author else "Former user",
                "comment": comment.comment,
                "created_at": comment.created_at,
            }
        )
    for item in page_rows:
        if not item["decisions"]:
            item["decisions"] = decisions_by_measure.get(item["id"], [])
        item["comments"] = comments_by_measure.get(item["id"], [])
    owner_id = (
        db.scalar(
            select(DataOwnerAssignment.user_id)
            .where(
                DataOwnerAssignment.dataset_id == dataset_id, DataOwnerAssignment.active.is_(True)
            )
            .order_by(DataOwnerAssignment.created_at)
            .limit(1)
        )
        or dataset.owner_user_id
    )
    owner = db.get(User, owner_id) if owner_id else None
    for item in page_rows:
        item["owner"] = owner.display_name if owner else "Unassigned"
    matched_count = sum(item["status"] == "matched" for item in all_rows)
    unreconciled_count = sum(item["status"] == "unreconciled" for item in all_rows)
    definition_count = sum(item["status"] == "definition_confirmation" for item in all_rows)
    charts = _reconciliation_charts(db, run, all_rows)
    programme_query = (
        select(AppReconciliationMeasure.programme)
        .join(AppValidationRun, AppValidationRun.id == AppReconciliationMeasure.validation_run_id)
        .where(AppValidationRun.dataset_id == dataset_id)
        .distinct()
        .order_by(AppReconciliationMeasure.programme)
    )
    available_programmes = [
        value for value in db.scalars(programme_query).all() if value is not None
    ]
    return {
        "items": page_rows,
        "total": total,
        "limit": limit,
        "offset": offset,
        "summary": {
            "measure_count": total,
            "matched_count": matched_count,
            "unreconciled_count": unreconciled_count,
            "definition_confirmation_count": definition_count,
        },
        "charts": charts,
        "comparison_type": comparison_type,
        "previous_version_available": previous_version_available,
        "available_programmes": available_programmes,
    }


@router.get("/datasets/{dataset_id}/reconciliation-measures/export.csv")
def export_reconciliation_measures(
    dataset_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
    validation_run_id: UUID | None = None,
    measure_status: Literal["all", "matched", "unreconciled"] = "all",
    comparison_type: Literal[
        "summary_rows", "indicator_narrative", "summary_rows_narrative", "current_previous"
    ] = "summary_rows",
    programme: str | None = None,
    search: str | None = None,
) -> Response:
    _require(actor, "reconciliation.export", "reconciliation.read")
    first_page = list_reconciliation_measures(
        dataset_id,
        actor,
        db,
        validation_run_id=validation_run_id,
        measure_status=measure_status,
        comparison_type=comparison_type,
        programme=programme,
        search=search,
        limit=250,
        offset=0,
    )
    total = int(first_page["total"])
    if total > 5000:
        raise _error(
            "EXPORT_TOO_LARGE", "Filter the reconciliation results to 5,000 measures or fewer.", 413
        )
    export_rows = list(first_page["items"])
    for page_offset in range(250, total, 250):
        page = list_reconciliation_measures(
            dataset_id,
            actor,
            db,
            validation_run_id=validation_run_id,
            measure_status=measure_status,
            comparison_type=comparison_type,
            programme=programme,
            search=search,
            limit=250,
            offset=page_offset,
        )
        export_rows.extend(page["items"])
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(
        [
            "Measure",
            "Programme",
            "Source A",
            "Source B",
            "Source C",
            "Difference",
            "Unit",
            "Status",
            "Owner",
            "Decision",
            "Decision rationale",
            "Source evidence",
            "Data origin",
        ]
    )
    for item in export_rows:
        decisions = item.get("decisions") or []
        latest = decisions[-1] if decisions else {}
        evidence = item.get("source_evidence") or {}
        source_a = item.get("source_a")
        source_b = item.get("source_b")
        if source_a is None:
            source_a = evidence.get("source_a_value")
        if source_b is None:
            source_b = evidence.get("source_b_value")
        cells = [
            item.get("measure"),
            item.get("programme"),
            source_a,
            source_b,
            item.get("source_c"),
            item.get("difference"),
            item.get("unit"),
            item.get("status"),
            item.get("owner"),
            latest.get("decision"),
            latest.get("rationale"),
            json.dumps(_json_safe(evidence)),
            item.get("data_origin"),
        ]
        writer.writerow(
            [
                "'" + cell
                if isinstance(cell, str) and cell.lstrip().startswith(("=", "+", "-", "@"))
                else cell
                for cell in cells
            ]
        )
    return Response(
        content="\ufeff" + stream.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="app-reconciliation-{dataset_id}.csv"'
        },
    )


def _stored_reconciliation_rows(
    db: Session,
    run: AppValidationRun,
    measure_filter: str,
    programme: str | None,
    search: str | None,
) -> list[dict[str, object]]:
    query = select(AppReconciliationMeasure).where(
        AppReconciliationMeasure.validation_run_id == run.id
    )
    if measure_filter == "summary_rows":
        query = query.where(
            AppReconciliationMeasure.measure.notin_(
                {"narrative_ahead_count", "narrative_indicator_status"}
            )
        )
    elif measure_filter == "indicator_narrative":
        query = query.where(
            AppReconciliationMeasure.measure.in_(
                {"narrative_ahead_count", "narrative_indicator_status"}
            )
        )
    if programme:
        query = query.where(AppReconciliationMeasure.programme == programme)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            AppReconciliationMeasure.measure.ilike(term)
            | AppReconciliationMeasure.programme.ilike(term)
        )
    measures = db.scalars(
        query.order_by(AppReconciliationMeasure.programme, AppReconciliationMeasure.measure).limit(
            10000
        )
    ).all()
    return [
        {
            "id": measure.id,
            "validation_run_id": run.id,
            "dataset_version_id": run.dataset_version_id,
            "run_created_at": run.created_at,
            "measure": measure.measure,
            "programme": measure.programme,
            "source_a": measure.source_a,
            "source_b": measure.source_b,
            "source_c": measure.source_c,
            "difference": measure.difference,
            "unit": measure.unit,
            "status": measure.status,
            "source_evidence": measure.source_evidence,
            "data_origin": measure.data_origin,
            "decisions": [],
        }
        for measure in measures
    ]


def _reconciliation_charts(
    db: Session,
    run: AppValidationRun | None,
    items: list[dict[str, object]],
) -> dict[str, list[dict[str, object]]]:
    status_distribution = [
        {
            "label": label.replace("_", " ").title(),
            "value": sum(item.get("status") == label for item in items),
        }
        for label in ("matched", "unreconciled", "definition_confirmation")
    ]
    by_programme: dict[str, int] = {}
    source_comparison = []
    for item in items:
        if item.get("status") != "matched":
            label = str(item.get("programme") or "Unassigned")
            by_programme[label] = by_programme.get(label, 0) + 1
        source_a = _decimal_field(item.get("source_a"))
        source_b = _decimal_field(item.get("source_b"))
        if source_a is not None and source_b is not None:
            source_comparison.append(
                {
                    "label": f"{item.get('measure')} · {item.get('programme') or 'All programmes'}",
                    "value": float(abs(source_a - source_b)),
                }
            )
    source_comparison.sort(key=lambda row: float(row["value"]), reverse=True)
    by_dimension: list[dict[str, object]] = []
    if run is not None:
        rows = db.execute(
            select(AppValidationFinding.dimension, func.count(AppValidationFinding.id))
            .where(
                AppValidationFinding.validation_run_id == run.id,
                AppValidationFinding.status.notin_(("resolved", "exception_accepted")),
            )
            .group_by(AppValidationFinding.dimension)
        ).all()
        by_dimension = [{"label": dimension, "value": count} for dimension, count in rows]
    return {
        "source_comparison": source_comparison[:20],
        "status_distribution": status_distribution,
        "discrepancies_by_programme": [
            {"label": label, "value": count}
            for label, count in sorted(by_programme.items(), key=lambda item: item[1], reverse=True)
        ],
        "discrepancies_by_dimension": by_dimension,
    }


@router.get("/datasets/{dataset_id}/readiness")
def get_dataset_readiness(
    dataset_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.readiness.read")
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or not _dataset_access(db, actor, dataset):
        raise _error("DATASET_NOT_FOUND", "The dataset could not be found.", 404)
    run = db.scalar(
        select(AppValidationRun)
        .where(AppValidationRun.dataset_id == dataset_id)
        .order_by(AppValidationRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        return {
            "dataset_id": dataset_id,
            "validation_run_id": None,
            "readiness": "NOT_ASSESSED",
            "reasons": [{"code": "VALIDATION_NOT_RUN"}],
        }
    version = db.get(DatasetVersion, run.dataset_version_id)
    return {
        "dataset_id": dataset_id,
        "validation_run_id": run.id,
        "dataset_version_id": run.dataset_version_id,
        "dataset_version_number": version.version_number if version else None,
        "readiness": (run.summary or {}).get("readiness", "NOT_ASSESSED"),
        "reasons": (run.summary or {}).get("readiness_reasons", []),
        "data_origin": (run.summary or {}).get("data_origin", "UNCLASSIFIED"),
        "assessed_at": run.completed_at,
    }


@router.get("/validation-runs/{validation_run_id}")
def get_validation_run(
    validation_run_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.read", "app.records.read", "app.evidence.read")
    run = db.get(AppValidationRun, validation_run_id)
    dataset = db.get(Dataset, run.dataset_id) if run else None
    if run is None or dataset is None or not _dataset_access(db, actor, dataset):
        raise _error("VALIDATION_RUN_NOT_FOUND", "The validation run could not be found.", 404)
    findings = db.scalars(
        select(AppValidationFinding)
        .where(AppValidationFinding.validation_run_id == run.id)
        .order_by(AppValidationFinding.severity.desc(), AppValidationFinding.discrepancy_id)
    ).all()
    evidence_by_finding: dict[UUID, list[dict[str, object]]] = {}
    for item in (
        db.scalars(
            select(AppFindingEvidence).where(
                AppFindingEvidence.finding_id.in_([row.id for row in findings])
            )
        ).all()
        if findings
        else []
    ):
        evidence_by_finding.setdefault(item.finding_id, []).append(item.evidence)
    records = db.scalars(
        select(AppPerformanceRecord)
        .where(AppPerformanceRecord.ingestion_run_id == run.ingestion_run_id)
        .order_by(AppPerformanceRecord.worksheet_index, AppPerformanceRecord.source_row_number)
    ).all()
    measures = db.scalars(
        select(AppReconciliationMeasure)
        .where(AppReconciliationMeasure.validation_run_id == run.id)
        .order_by(AppReconciliationMeasure.programme, AppReconciliationMeasure.measure)
    ).all()
    rule_results = db.scalars(
        select(AppValidationRuleResult).where(AppValidationRuleResult.validation_run_id == run.id)
    ).all()
    comments = (
        db.scalars(
            select(AppFindingComment)
            .where(AppFindingComment.finding_id.in_([row.id for row in findings]))
            .order_by(AppFindingComment.created_at)
        ).all()
        if findings
        else []
    )
    comments_by_finding: dict[UUID, list[dict[str, object]]] = {}
    for comment in comments:
        comments_by_finding.setdefault(comment.finding_id, []).append(
            {
                "id": comment.id,
                "author_id": comment.author_id,
                "comment": comment.comment,
                "created_at": comment.created_at,
            }
        )
    history_rows = (
        db.scalars(
            select(AppFindingHistory)
            .where(AppFindingHistory.finding_id.in_([row.id for row in findings]))
            .order_by(AppFindingHistory.created_at)
        ).all()
        if findings
        else []
    )
    history_by_finding: dict[UUID, list[dict[str, object]]] = {}
    for item in history_rows:
        history_by_finding.setdefault(item.finding_id, []).append(
            {
                "id": item.id,
                "actor_id": item.actor_id,
                "action": item.action,
                "previous_state": item.previous_state,
                "new_state": item.new_state,
                "created_at": item.created_at,
            }
        )
    exceptions_by_finding: dict[UUID, list[AppValidationException]] = {}
    exceptions = (
        db.scalars(
            select(AppValidationException)
            .where(AppValidationException.finding_id.in_([row.id for row in findings]))
            .order_by(AppValidationException.created_at.desc())
        ).all()
        if findings
        else []
    )
    for exception in exceptions:
        exceptions_by_finding.setdefault(exception.finding_id, []).append(exception)
    decisions = db.scalars(
        select(AppReconciliationDecision)
        .join(
            AppReconciliationMeasure,
            AppReconciliationMeasure.id == AppReconciliationDecision.measure_id,
        )
        .where(AppReconciliationMeasure.validation_run_id == run.id)
        .order_by(AppReconciliationDecision.created_at)
    ).all()
    decisions_by_measure: dict[UUID, list[dict[str, object]]] = {}
    for decision in decisions:
        decisions_by_measure.setdefault(decision.measure_id, []).append(
            {
                "id": decision.id,
                "decided_by": decision.decided_by,
                "decision": decision.decision,
                "rationale": decision.rationale,
                "created_at": decision.created_at,
            }
        )
    dataset_version = db.get(DatasetVersion, run.dataset_version_id)
    ingestion = db.get(AppIngestionRun, run.ingestion_run_id)
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "dataset_version_id": run.dataset_version_id,
        "dataset_version_number": dataset_version.version_number if dataset_version else None,
        "narrative_dataset_version_id": run.narrative_dataset_version_id,
        "reference_dataset_version_id": run.reference_dataset_version_id,
        "rule_set_name": run.rule_set_name,
        "rule_set_version": run.rule_set_version,
        "status": run.status,
        "summary": run.summary,
        "source_sha256": ingestion.source_sha256 if ingestion else None,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "rule_results": [
            {"rule_id": row.rule_id, "status": row.status, "finding_count": row.finding_count}
            for row in rule_results
        ],
        "findings": [
            {
                "id": row.id,
                "rule_id": row.rule_id,
                "discrepancy_id": row.discrepancy_id,
                "severity": row.severity,
                "dimension": row.dimension,
                "description": row.description,
                "recommended_action": row.recommended_action,
                "programme": row.programme,
                "indicator_id": row.indicator_id,
                "status": row.status,
                "assigned_to": row.assigned_to,
                "publication_blocking": row.publication_blocking,
                "evidence": evidence_by_finding.get(row.id, []),
                "comments": comments_by_finding.get(row.id, []),
                "history": history_by_finding.get(row.id, []),
                "exception": (
                    {
                        "id": exceptions_by_finding[row.id][0].id,
                        "status": exceptions_by_finding[row.id][0].status,
                        "rationale": exceptions_by_finding[row.id][0].rationale,
                        "decision_rationale": exceptions_by_finding[row.id][0].decision_rationale,
                    }
                    if exceptions_by_finding.get(row.id)
                    else None
                ),
            }
            for row in findings
        ],
        "records": [
            {
                "id": row.id,
                "indicator_id": row.indicator_id,
                "indicator_name": row.indicator_name,
                "programme": row.programme,
                "financial_year": row.financial_year,
                "reporting_period": row.reporting_period,
                "annual_target": row.annual_target,
                "period_target": row.period_target,
                "period_actual": row.period_actual,
                "cumulative_actual": row.cumulative_actual,
                "baseline_value": row.baseline_value,
                "reported_variance": row.reported_variance,
                "calculated_variance": row.calculated_variance,
                "reported_achievement_percentage": row.reported_achievement_percentage,
                "calculated_achievement_percentage": row.calculated_achievement_percentage,
                "reported_status": row.reported_status,
                "calculation_state": row.calculation_state,
                "validation_status": row.validation_status,
                "worksheet_name": row.worksheet_name,
                "source_row_number": row.source_row_number,
                "data_origin": row.data_origin,
            }
            for row in records
        ],
        "measures": [
            {
                "id": row.id,
                "measure": row.measure,
                "programme": row.programme,
                "source_a": row.source_a,
                "source_b": row.source_b,
                "source_c": row.source_c,
                "difference": row.difference,
                "unit": row.unit,
                "status": row.status,
                "source_evidence": row.source_evidence,
                "data_origin": row.data_origin,
                "decisions": decisions_by_measure.get(row.id, []),
            }
            for row in measures
        ],
    }


def _validation_report_metadata(db: Session, actor: Actor, run_id: UUID) -> dict[str, object]:
    run = db.get(AppValidationRun, run_id)
    if run is None:
        raise _error("VALIDATION_RUN_NOT_FOUND", "The validation run could not be found.", 404)
    dataset = db.get(Dataset, run.dataset_id)
    version = db.get(DatasetVersion, run.dataset_version_id)
    ingestion = db.get(AppIngestionRun, run.ingestion_run_id)
    template = db.get(MappingTemplate, ingestion.mapping_template_id) if ingestion else None
    financial_year = (
        db.get(FinancialYear, version.financial_year_id)
        if version and version.financial_year_id
        else None
    )
    period = (
        db.get(ReportingPeriod, version.reporting_period_id)
        if version and version.reporting_period_id
        else None
    )
    dependencies: list[dict[str, object]] = []
    for name, version_id in (
        ("APP workbook", run.dataset_version_id),
        ("Performance narrative", run.narrative_dataset_version_id),
        ("Indicator register", run.reference_dataset_version_id),
    ):
        dependency_version = db.get(DatasetVersion, version_id) if version_id else None
        dependency_dataset = (
            db.get(Dataset, dependency_version.dataset_id) if dependency_version else None
        )
        if dependency_version is None or dependency_dataset is None:
            dependencies.append({"name": name, "required": True, "status": "missing"})
            continue
        if not _dataset_access(db, actor, dependency_dataset):
            dependencies.append({"name": name, "required": True, "status": "restricted"})
            continue
        source_file = db.scalar(
            select(DatasetFile).where(DatasetFile.dataset_version_id == dependency_version.id)
        )
        dependencies.append(
            {
                "name": name,
                "required": True,
                "status": "available" if source_file else "missing",
                "dataset_version": dependency_version.version_number,
                "filename": source_file.original_filename if source_file else None,
                "sha256": source_file.sha256 if source_file else None,
            }
        )
    return {
        "dataset_name": dataset.name if dataset else None,
        "financial_year": financial_year.label
        if financial_year
        else run.context_snapshot.get("financial_year"),
        "reporting_period": period.code if period else run.context_snapshot.get("reporting_period"),
        "dataset_version": version.version_number if version else None,
        "source_sha256": ingestion.source_sha256 if ingestion else None,
        "mapping_template": (
            f"{template.name} v{ingestion.mapping_template_version}"
            if template and ingestion
            else "Unavailable"
        ),
        "rule_set_name": run.rule_set_name,
        "rule_set_version": run.rule_set_version,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "dependencies": dependencies,
        "readiness": (run.summary or {}).get("readiness"),
        "readiness_reasons": (run.summary or {}).get("readiness_reasons", []),
    }


def _export_validation_report(
    validation_run_id: UUID,
    request: Request,
    actor: Actor,
    db: Session,
    file_format: str,
) -> Response:
    _require(
        actor,
        "app.validation.read",
        "app.validation.export",
        "app.records.read",
        "app.evidence.read",
    )
    report = get_validation_run(validation_run_id, actor, db)
    report["metadata"] = _validation_report_metadata(db, actor, validation_run_id)
    if file_format == "xlsx":
        content = build_excel_report(report)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = build_pdf_report(report)
        media_type = "application/pdf"
    record_event(
        db,
        request,
        "validation.report.exported",
        "success",
        actor_user_id=actor.user.id,
        details={"validation_run_id": str(validation_run_id), "format": file_format},
    )
    db.commit()
    filename = f"app-validation-{validation_run_id}.{file_format}"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/validation-runs/{validation_run_id}/export.xlsx")
def export_validation_excel(
    validation_run_id: UUID,
    request: Request,
    actor: OnboardedActor,
    db: DbSession,
) -> Response:
    return _export_validation_report(validation_run_id, request, actor, db, "xlsx")


@router.get("/validation-runs/{validation_run_id}/export.pdf")
def export_validation_pdf(
    validation_run_id: UUID,
    request: Request,
    actor: OnboardedActor,
    db: DbSession,
) -> Response:
    return _export_validation_report(validation_run_id, request, actor, db, "pdf")


@router.post("/validation-findings/{finding_id}/comments", status_code=status.HTTP_201_CREATED)
def add_finding_comment(
    finding_id: UUID,
    payload: FindingCommentInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.comment")
    finding, _run, _dataset = _finding_target(db, actor, finding_id)
    comment = payload.comment.strip()
    if not comment:
        raise _error("COMMENT_REQUIRED", "Enter a comment before saving.")
    row = AppFindingComment(finding_id=finding.id, author_id=actor.user.id, comment=comment)
    db.add(row)
    record_event(
        db,
        request,
        "validation.finding.comment_added",
        "success",
        actor_user_id=actor.user.id,
        details={
            "finding_id": str(finding.id),
            "validation_run_id": str(finding.validation_run_id),
        },
    )
    db.commit()
    return {
        "id": row.id,
        "finding_id": row.finding_id,
        "comment": row.comment,
        "created_at": row.created_at,
    }


@router.put("/validation-findings/{finding_id}/assignment")
def assign_finding(
    finding_id: UUID,
    payload: FindingAssignmentInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.assign")
    finding, run, _dataset = _finding_target(db, actor, finding_id)
    if payload.assigned_to:
        target = db.get(User, payload.assigned_to)
        eligible_role = db.scalar(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == payload.assigned_to,
                Role.code.in_({"performance_officer", "data_steward", "data_owner"}),
            )
        )
        if target is None or eligible_role is None or target.status != "active":
            raise _error("ASSIGNEE_NOT_ELIGIBLE", "Assign the finding to an active APP reviewer.")
    previous_assignee = finding.assigned_to
    finding.assigned_to = payload.assigned_to
    _finding_history(
        db,
        finding,
        actor.user.id,
        "assignment_changed",
        {"assigned_to": str(previous_assignee) if previous_assignee else None},
        {"assigned_to": str(payload.assigned_to) if payload.assigned_to else None},
    )
    record_event(
        db,
        request,
        "validation.finding.assigned",
        "success",
        actor_user_id=actor.user.id,
        details={
            "finding_id": str(finding.id),
            "assignee_id": str(payload.assigned_to) if payload.assigned_to else None,
        },
    )
    _notify(
        db,
        payload.assigned_to,
        "APP finding assigned",
        "An APP validation finding has been assigned to you.",
        f"/performance/validation-runs/{run.id}",
    )
    db.commit()
    return {"id": finding.id, "assigned_to": finding.assigned_to}


@router.patch("/validation-findings/{finding_id}/status")
def update_finding_status(
    finding_id: UUID,
    payload: FindingResolutionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.resolve")
    finding, run, _dataset = _finding_target(db, actor, finding_id)
    if finding.status.casefold() == "exception_accepted":
        raise _error(
            "FINDING_EXCEPTION_ACCEPTED", "An accepted exception cannot be resolved again.", 409
        )
    previous_status = finding.status
    finding.status = payload.status.upper()
    _finding_history(
        db,
        finding,
        actor.user.id,
        "status_changed",
        {"status": previous_status},
        {"status": finding.status},
    )
    db.add(
        AppFindingComment(
            finding_id=finding.id,
            author_id=actor.user.id,
            comment=f"{payload.status.replace('_', ' ').title()}: {payload.rationale.strip()}",
        )
    )
    readiness = _refresh_readiness(db, run)
    event = (
        "validation.finding.resolved"
        if payload.status == "resolved"
        else "validation.finding.correction_requested"
    )
    record_event(
        db,
        request,
        event,
        "success",
        actor_user_id=actor.user.id,
        details={"finding_id": str(finding.id), "readiness": readiness},
    )
    db.commit()
    return {"id": finding.id, "status": finding.status, "readiness": readiness}


@router.post("/validation-findings/{finding_id}/exceptions", status_code=status.HTTP_201_CREATED)
def request_finding_exception(
    finding_id: UUID,
    payload: ExceptionRequestInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.exception.request")
    finding, _run, dataset = _finding_target(db, actor, finding_id)
    pending = db.scalar(
        select(AppValidationException.id).where(
            AppValidationException.finding_id == finding.id,
            AppValidationException.status == "pending",
        )
    )
    if pending:
        raise _error(
            "EXCEPTION_ALREADY_PENDING",
            "This finding already has a pending exception request.",
            409,
        )
    exception = AppValidationException(
        finding_id=finding.id,
        requested_by=actor.user.id,
        status="pending",
        rationale=payload.rationale.strip(),
    )
    db.add(exception)
    db.flush()
    record_event(
        db,
        request,
        "validation.exception.requested",
        "success",
        actor_user_id=actor.user.id,
        details={"exception_id": str(exception.id), "finding_id": str(finding.id)},
    )
    _notify(
        db,
        dataset.owner_user_id,
        "APP exception requires Data Owner review",
        "A validation exception request requires your review.",
        f"/performance/validation-runs/{finding.validation_run_id}",
    )
    db.commit()
    return {"id": exception.id, "finding_id": exception.finding_id, "status": exception.status}


@router.post("/validation-exceptions/{exception_id}/decision")
def decide_finding_exception(
    exception_id: UUID,
    payload: ExceptionDecisionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "app.validation.accept_exception", "datasets:authorize")
    exception = db.get(AppValidationException, exception_id)
    if exception is None:
        raise _error(
            "VALIDATION_EXCEPTION_NOT_FOUND", "The exception request could not be found.", 404
        )
    finding, run, dataset = _finding_target(db, actor, exception.finding_id)
    if not _assigned_owner(db, actor, dataset):
        raise _error(
            "DATA_OWNER_DECISION_REQUIRED",
            "Only the assigned Data Owner may decide this request.",
            403,
        )
    if exception.status != "pending":
        raise _error(
            "VALIDATION_EXCEPTION_DECIDED", "This exception request has already been decided.", 409
        )
    previous_status = finding.status
    exception.status = payload.decision
    exception.decided_by = actor.user.id
    exception.decision_rationale = payload.rationale.strip()
    exception.decided_at = datetime.now(UTC)
    if payload.decision == "accepted":
        finding.status = "EXCEPTION_ACCEPTED"
        finding.accepted_exception_id = exception.id
    _finding_history(
        db,
        finding,
        actor.user.id,
        f"exception_{payload.decision}",
        {"status": previous_status},
        {"status": finding.status, "exception_id": str(exception.id)},
    )
    readiness = _refresh_readiness(db, run)
    event = (
        "validation.exception.accepted"
        if payload.decision == "accepted"
        else "validation.exception.rejected"
    )
    record_event(
        db,
        request,
        event,
        "success",
        actor_user_id=actor.user.id,
        details={
            "exception_id": str(exception.id),
            "finding_id": str(finding.id),
            "readiness": readiness,
        },
    )
    _notify(
        db,
        exception.requested_by,
        "APP exception request decided",
        f"The Data Owner recorded: {payload.decision}.",
        f"/performance/validation-runs/{run.id}",
    )
    db.commit()
    return {"id": exception.id, "status": exception.status, "readiness": readiness}


@router.post("/reconciliation-measures/{measure_id}/comments", status_code=status.HTTP_201_CREATED)
def add_reconciliation_comment(
    measure_id: UUID,
    payload: ReconciliationCommentInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "reconciliation.read", "reconciliation.prepare")
    measure = db.get(AppReconciliationMeasure, measure_id)
    run = db.get(AppValidationRun, measure.validation_run_id) if measure else None
    dataset = db.get(Dataset, run.dataset_id) if run else None
    if measure is None or run is None or dataset is None or not _dataset_access(db, actor, dataset):
        raise _error(
            "RECONCILIATION_MEASURE_NOT_FOUND",
            "The reconciliation measure could not be found.",
            404,
        )
    comment = AppReconciliationComment(
        measure_id=measure.id,
        author_id=actor.user.id,
        comment=payload.comment.strip(),
    )
    db.add(comment)
    record_event(
        db,
        request,
        "reconciliation.comment.added",
        "success",
        actor_user_id=actor.user.id,
        details={"measure_id": str(measure.id), "validation_run_id": str(run.id)},
    )
    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "measure_id": comment.measure_id,
        "author_id": comment.author_id,
        "comment": comment.comment,
        "created_at": comment.created_at,
    }


@router.post("/reconciliation-measures/{measure_id}/decision", status_code=status.HTTP_201_CREATED)
def decide_reconciliation_measure(
    measure_id: UUID,
    payload: ReconciliationDecisionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "reconciliation.decide", "datasets:authorize")
    measure = db.get(AppReconciliationMeasure, measure_id)
    run = db.get(AppValidationRun, measure.validation_run_id) if measure else None
    dataset = db.get(Dataset, run.dataset_id) if run else None
    if measure is None or run is None or dataset is None or not _dataset_access(db, actor, dataset):
        raise _error(
            "RECONCILIATION_MEASURE_NOT_FOUND",
            "The reconciliation measure could not be found.",
            404,
        )
    if not _assigned_owner(db, actor, dataset):
        raise _error(
            "DATA_OWNER_DECISION_REQUIRED",
            "Only the assigned Data Owner may decide this measure.",
            403,
        )
    decision = AppReconciliationDecision(
        measure_id=measure.id,
        decided_by=actor.user.id,
        decision=payload.decision,
        rationale=payload.rationale.strip(),
    )
    db.add(decision)
    readiness = _refresh_readiness(db, run)
    record_event(
        db,
        request,
        "reconciliation.decision.recorded",
        "success",
        actor_user_id=actor.user.id,
        details={
            "measure_id": str(measure.id),
            "decision": payload.decision,
            "readiness": readiness,
        },
    )
    record_event(
        db,
        request,
        "app.readiness.changed",
        "success",
        actor_user_id=actor.user.id,
        details={"dataset_version_id": str(run.dataset_version_id), "readiness": readiness},
    )
    _notify(
        db,
        run.triggered_by,
        "APP reconciliation decision recorded",
        "A Data Owner decision was recorded for an APP reconciliation measure.",
        f"/performance/validation-runs/{run.id}",
    )
    db.commit()
    return {
        "id": decision.id,
        "measure_id": decision.measure_id,
        "decision": decision.decision,
        "readiness": readiness,
    }
