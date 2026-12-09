"""Governed catalogue, resumable upload, profiling and owner authorisation API."""

from __future__ import annotations

import hashlib
import json
import math
import re
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path, PureWindowsPath
from typing import Annotated
from uuid import UUID, uuid4

import anyio
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.core.config import get_settings
from app.models.identity import FinancialYear, Notification, ReportingPeriod, Role, User, UserRole
from app.modules.catalogue.models import (
    AuthorisationAttachment,
    AuthorisationDecision,
    ColumnProfile,
    DataOwnerAssignment,
    DataPurpose,
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetCategory,
    DatasetCollection,
    DatasetCollectionItem,
    DatasetColumn,
    DatasetColumnMapping,
    DatasetColumnTreatment,
    DatasetFile,
    DatasetLineageNode,
    DatasetProfile,
    DatasetVersion,
    DatasetWorksheet,
    FileScanResult,
    IngestionFinding,
    IngestionJob,
    MappingTemplate,
    MappingTemplateField,
    UploadChunk,
    UploadDraft,
    UploadSession,
)
from app.modules.catalogue.schemas import (
    AuthorisationDecisionInput,
    CategoryCreate,
    CollectionCreate,
    CollectionItemInput,
    MappingTemplateCreate,
    MappingTemplateVersionCreate,
    UploadCreate,
    UploadDraftUpdate,
    UploadSubmission,
    WorksheetSelection,
)
from app.modules.catalogue.services.file_validation_service import (
    FileValidationError,
    validate_upload_file,
)
from app.modules.catalogue.services.malware_scan_service import MalwareScanner
from app.modules.catalogue.services.mapping_service import (
    is_summary_worksheet,
    suggest_mappings,
    validate_mappings,
)
from app.modules.catalogue.services.profiling_service import profile_file
from app.modules.catalogue.services.storage_service import StorageError, get_storage_service
from app.modules.catalogue.services.synthetic_test_service import (
    SYNTHETIC_TEST_MARKER,
    is_known_synthetic_fixture,
    local_synthetic_fixture_hashes,
)
from app.modules.catalogue.services.workbook_service import discover_worksheets
from app.services.audit import record_event

router = APIRouter(prefix="/catalogue", tags=["Data Catalogue and Ingestion"])

_SENSITIVITY_LEVELS = ("unclassified", "public", "internal", "restricted", "highly_restricted")
_TREATMENTS = {"show", "mask", "pseudonymise", "generalise", "drop", "review"}
_LAWFUL_BASES = {
    "not_applicable",
    "consent",
    "contract",
    "legal_obligation",
    "public_function",
}
_STUDENT_ACCESS = {"no_access", "masked_copy_only", "aggregated_only"}
_MAX_EVIDENCE_BYTES = 10 * 1024 * 1024


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _require(actor: Actor, permission: str) -> None:
    if permission not in actor.permissions:
        raise _error(403, "PERMISSION_DENIED", "You do not have access to this resource.")


def _safe_filename(value: str) -> str:
    filename = PureWindowsPath(value.replace("/", "\\")).name.strip()
    if not filename or len(filename) > 255 or any(ord(char) < 32 for char in filename):
        raise _error(422, "FILENAME_INVALID", "Choose a valid file name.")
    return filename


def _upload(db: Session, upload_id: UUID, user_id: UUID, *, lock: bool = False) -> UploadSession:
    statement = select(UploadSession).where(
        UploadSession.id == upload_id,
        UploadSession.uploader_id == user_id,
    )
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    session = db.scalar(statement)
    if not session:
        raise _error(404, "UPLOAD_NOT_FOUND", "The upload session could not be found.")
    if session.status == "expired" or (
        session.expires_at <= datetime.now(UTC) and session.status not in {"submitted", "cancelled"}
    ):
        raise _error(410, "UPLOAD_EXPIRED", "This upload has expired. Start a new upload.")
    return session


def _current_authorisation_id():
    return (
        select(DatasetVersion.authorisation_id)
        .where(DatasetVersion.dataset_id == Dataset.id)
        .order_by(DatasetVersion.version_number.desc())
        .limit(1)
        .correlate(Dataset)
        .scalar_subquery()
    )


def _catalogue_visibility(actor: Actor):
    today = date.today()
    approval = select(DatasetAuthorisation.id).where(
        DatasetAuthorisation.id == _current_authorisation_id(),
        DatasetAuthorisation.purpose_id == Dataset.permitted_purpose_id,
        DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
        DatasetAuthorisation.valid_from <= today,
        DatasetAuthorisation.valid_until >= today,
    )
    grant = select(DatasetAccessGrant.id).where(
        DatasetAccessGrant.dataset_id == Dataset.id,
        DatasetAccessGrant.user_id == actor.user.id,
        DatasetAccessGrant.purpose_id == Dataset.permitted_purpose_id,
        DatasetAccessGrant.revoked_at.is_(None),
        DatasetAccessGrant.valid_from <= today,
        DatasetAccessGrant.valid_until >= today,
    )
    return (
        Dataset.archived_at.is_(None),
        Dataset.authorisation_status.in_(("approved", "approved_with_conditions")),
        approval.exists(),
        or_(Dataset.sensitivity != "highly_restricted", grant.exists()),
    )


def _assigned_owner(db: Session, actor: Actor, dataset_id: UUID) -> bool:
    return (
        db.scalar(
            select(DataOwnerAssignment.id).where(
                DataOwnerAssignment.dataset_id == dataset_id,
                DataOwnerAssignment.user_id == actor.user.id,
                DataOwnerAssignment.active.is_(True),
            )
        )
        is not None
    )


def _dataset_actions(actor: Actor, dataset: Dataset, delegated: bool) -> dict[str, bool]:
    governs = actor.user.id == dataset.owner_user_id or delegated
    prepares = governs or actor.user.id in {dataset.created_by, dataset.steward_user_id}
    return {
        "can_upload_version": not dataset.archived_at
        and prepares
        and "datasets:upload" in actor.permissions,
        "can_archive": not dataset.archived_at
        and governs
        and "datasets:archive" in actor.permissions,
    }


def _workflow_access(db: Session, actor: Actor, dataset: Dataset) -> bool:
    if "datasets:upload" in actor.permissions and actor.user.id in {
        dataset.created_by,
        dataset.owner_user_id,
        dataset.steward_user_id,
    }:
        return True
    return "datasets:authorize" in actor.permissions and _assigned_owner(db, actor, dataset.id)


def _permission_to_view_dataset(actor: Actor, dataset: Dataset, db: Session) -> bool:
    if _workflow_access(db, actor, dataset):
        return True
    return (
        "datasets:view_approved" in actor.permissions
        and db.scalar(
            select(Dataset.id).where(Dataset.id == dataset.id, *_catalogue_visibility(actor))
        )
        is not None
    )


def _version_target(db: Session, actor: Actor, dataset_id: UUID) -> Dataset:
    dataset = db.scalar(
        select(Dataset)
        .where(Dataset.id == dataset_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if dataset is None:
        raise _error(404, "DATASET_NOT_FOUND", "The dataset could not be found.")
    if not _workflow_access(db, actor, dataset):
        raise _error(403, "DATASET_VERSION_DENIED", "This dataset is not assigned to you.")
    if dataset.archived_at:
        raise _error(409, "DATASET_ARCHIVED", "An archived dataset cannot receive new versions.")
    return dataset


def _dataset_or_404(db: Session, dataset_id: UUID) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise _error(404, "DATASET_NOT_FOUND", "The dataset could not be found.")
    return dataset


def _worksheet_payload(sheet: DatasetWorksheet) -> dict[str, object]:
    return {
        "id": sheet.id,
        "sheet_name": sheet.sheet_name,
        "sheet_index": sheet.sheet_index,
        "selected": sheet.selected,
        "hidden": sheet.hidden,
        "row_count": sheet.row_count,
        "column_count": sheet.column_count,
        "header_row": sheet.header_row,
        "merged_cell_count": sheet.merged_cell_count,
        "formula_count": sheet.formula_count,
        "processing_status": sheet.processing_status,
    }


def _upload_payload(db: Session, session: UploadSession) -> dict[str, object]:
    chunks = list(
        db.scalars(select(UploadChunk).where(UploadChunk.upload_session_id == session.id)).all()
    )
    received = {chunk.chunk_index for chunk in chunks}
    worksheets: list[dict[str, object]] = []
    dataset_file = db.scalar(select(DatasetFile).where(DatasetFile.upload_session_id == session.id))
    if dataset_file:
        worksheets = [
            _worksheet_payload(sheet)
            for sheet in db.scalars(
                select(DatasetWorksheet)
                .where(DatasetWorksheet.dataset_file_id == dataset_file.id)
                .order_by(DatasetWorksheet.sheet_index)
            ).all()
        ]
    draft = dict(session.draft_data or {})
    evidence = draft.get("evidence")
    if isinstance(evidence, dict):
        draft["evidence"] = {
            name: value for name, value in evidence.items() if name != "storage_key"
        }
    return {
        "id": session.id,
        "target_dataset_id": session.target_dataset_id,
        "filename": session.original_filename,
        "file_size": session.total_size,
        "chunk_size": session.chunk_size,
        "total_chunks": session.total_chunks,
        "received_chunks": sorted(received),
        "missing_chunks": sorted(set(range(session.total_chunks)) - received),
        "status": session.status,
        "current_step": session.current_step,
        "expires_at": session.expires_at,
        "worksheets": worksheets,
        "draft_data": draft,
    }


def _copy_stored_file(key: str, target: Path) -> None:
    with get_storage_service().open(key) as source, target.open("wb") as destination:
        while chunk := source.read(1024 * 1024):
            destination.write(chunk)


def _scan_and_discover(db: Session, session: UploadSession, dataset_file: DatasetFile) -> None:
    with tempfile.TemporaryDirectory(prefix="chieta-ingest-") as temporary_directory:
        local_path = Path(temporary_directory) / session.original_filename
        _copy_stored_file(dataset_file.storage_key, local_path)
        scan = MalwareScanner().scan(local_path)
        db.add(
            FileScanResult(
                upload_session_id=session.id,
                dataset_file_id=dataset_file.id,
                status=scan.status,
                scanner_name=scan.scanner,
                result=scan.result,
                details={},
            )
        )
        if scan.status != "passed":
            session.status = "scan_unavailable" if scan.status == "unavailable" else "scan_failed"
            dataset_file.storage_zone = "quarantine"
            return
        sheets = discover_worksheets(local_path, session.file_format, session.original_filename)
        for item in sheets:
            db.add(
                DatasetWorksheet(
                    dataset_file_id=dataset_file.id,
                    sheet_name=str(item["sheet_name"]),
                    sheet_index=int(item["sheet_index"]),
                    selected=False,
                    hidden=bool(item["hidden"]),
                    row_count=int(item["row_count"]),
                    column_count=int(item["column_count"]),
                    header_row=int(item["header_row"]),
                    merged_cell_count=int(item["merged_cell_count"]),
                    formula_count=int(item["formula_count"]),
                    processing_status=str(item["processing_status"]),
                )
            )
        session.status = "scanned"


def _notify(db: Session, user_id: UUID, title: str, body: str, route: str) -> None:
    db.add(
        Notification(
            user_id=user_id,
            category="authorisation",
            title=title[:180],
            body=body[:2000],
            route=route[:300],
        )
    )


def _owner_is_data_owner(db: Session, user_id: UUID) -> bool:
    return (
        db.scalar(
            select(UserRole.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id, Role.name == "Data Owner")
        )
        is not None
    )


def _template_fields(db: Session, template_id: UUID | None) -> list[dict[str, object]]:
    if template_id is None:
        return []
    template = db.get(MappingTemplate, template_id)
    if not template or not template.active:
        raise _error(422, "MAPPING_TEMPLATE_UNAVAILABLE", "Choose an active mapping template.")
    fields = db.scalars(
        select(MappingTemplateField)
        .where(MappingTemplateField.template_id == template.id)
        .order_by(MappingTemplateField.position)
    ).all()
    return [
        {
            "canonical_field": field.canonical_field,
            "aliases": field.aliases,
            "expected_type": field.expected_type,
            "required": field.required,
            "position": field.position,
        }
        for field in fields
    ]


@router.get("/categories")
def list_categories(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    if (
        "datasets:view_approved" not in actor.permissions
        and "datasets:upload" not in actor.permissions
    ):
        raise _error(403, "PERMISSION_DENIED", "You do not have access to dataset categories.")
    return [
        {"id": item.id, "code": item.code, "name": item.name, "description": item.description}
        for item in db.scalars(
            select(DatasetCategory)
            .where(DatasetCategory.active.is_(True))
            .order_by(DatasetCategory.position)
        ).all()
    ]


@router.post("/categories", status_code=201)
def create_category(
    payload: CategoryCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:configure")
    if db.scalar(
        select(DatasetCategory.id).where(
            or_(
                DatasetCategory.code == payload.code,
                func.lower(DatasetCategory.name) == payload.name.strip().lower(),
            )
        )
    ):
        raise _error(409, "CATEGORY_EXISTS", "A category with that code or name already exists.")
    position = int(db.scalar(select(func.max(DatasetCategory.position))) or 0) + 1
    category = DatasetCategory(
        code=payload.code,
        name=payload.name.strip(),
        description=payload.description.strip(),
        position=position,
    )
    db.add(category)
    db.flush()
    record_event(
        db,
        request,
        "dataset.category.created",
        "success",
        actor_user_id=actor.user.id,
        details={"category_id": str(category.id), "code": category.code},
    )
    db.commit()
    return {
        "id": category.id,
        "code": category.code,
        "name": category.name,
        "description": category.description,
    }


@router.get("/purposes")
def list_approved_purposes(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "datasets:upload")
    return [
        {"id": item.id, "code": item.code, "name": item.name, "description": item.description}
        for item in db.scalars(
            select(DataPurpose)
            .where(DataPurpose.active.is_(True), DataPurpose.approved.is_(True))
            .order_by(DataPurpose.name)
        ).all()
    ]


@router.get("/mapping-templates")
def list_mapping_templates(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "datasets:upload")
    templates = db.scalars(
        select(MappingTemplate)
        .where(MappingTemplate.active.is_(True))
        .order_by(MappingTemplate.name)
    ).all()
    return [
        {
            "id": template.id,
            "code": template.code,
            "category": template.category,
            "name": template.name,
            "version": template.version,
            "fields": _template_fields(db, template.id),
        }
        for template in templates
    ]


@router.post("/mapping-templates", status_code=201)
def create_mapping_template(
    payload: MappingTemplateCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if not {"datasets:prepare", "datasets:configure"}.intersection(actor.permissions):
        raise _error(403, "PERMISSION_DENIED", "You cannot create mapping templates.")
    if db.scalar(select(MappingTemplate.id).where(MappingTemplate.code == payload.code)):
        raise _error(409, "MAPPING_TEMPLATE_EXISTS", "Choose a new code for this template.")
    fields = payload.fields
    codes = [field.canonical_field for field in fields]
    positions = [field.position for field in fields]
    if len(codes) != len(set(codes)) or len(positions) != len(set(positions)):
        raise _error(
            422,
            "MAPPING_TEMPLATE_FIELDS_INVALID",
            "Canonical field names and positions must be unique within a template.",
        )
    template = MappingTemplate(
        code=payload.code,
        category=payload.category,
        name=payload.name.strip(),
        version=1,
        active=True,
    )
    db.add(template)
    db.flush()
    for field in fields:
        db.add(
            MappingTemplateField(
                template_id=template.id,
                canonical_field=field.canonical_field,
                aliases=[alias.strip() for alias in field.aliases if alias.strip()],
                expected_type=field.expected_type,
                required=field.required,
                position=field.position,
            )
        )
    record_event(
        db,
        request,
        "dataset.mapping_template.created",
        "success",
        actor_user_id=actor.user.id,
        details={"template_id": str(template.id), "code": template.code},
    )
    db.commit()
    return {
        "id": template.id,
        "code": template.code,
        "category": template.category,
        "name": template.name,
        "version": template.version,
        "fields": _template_fields(db, template.id),
    }


@router.post("/mapping-templates/{template_id}/versions", status_code=201)
def create_mapping_template_version(
    template_id: UUID,
    payload: MappingTemplateVersionCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if not {"datasets:prepare", "datasets:configure"}.intersection(actor.permissions):
        raise _error(403, "PERMISSION_DENIED", "You cannot create mapping template versions.")
    previous = db.get(MappingTemplate, template_id)
    if not previous:
        raise _error(404, "MAPPING_TEMPLATE_NOT_FOUND", "The mapping template could not be found.")
    if not previous.active:
        raise _error(
            409,
            "MAPPING_TEMPLATE_VERSION_STALE",
            "Create the next version from the latest active template.",
        )
    related = db.scalars(select(MappingTemplate)).all()
    related = [
        item
        for item in related
        if item.code == previous.code or item.code.startswith(f"{previous.code}_v")
    ]
    version = max((item.version for item in related), default=previous.version) + 1
    code = f"{previous.code[:58]}_v{version}"
    if db.scalar(select(MappingTemplate.id).where(MappingTemplate.code == code)):
        raise _error(
            409, "MAPPING_TEMPLATE_VERSION_EXISTS", "A newer template version already exists."
        )
    fields = payload.fields
    codes = [field.canonical_field for field in fields]
    positions = [field.position for field in fields]
    if len(codes) != len(set(codes)) or len(positions) != len(set(positions)):
        raise _error(
            422,
            "MAPPING_TEMPLATE_FIELDS_INVALID",
            "Canonical field names and positions must be unique within a template.",
        )
    previous.active = False
    template = MappingTemplate(
        code=code,
        category=payload.category,
        name=f"{payload.name.strip()} v{version}"[:180],
        version=version,
        active=True,
    )
    db.add(template)
    db.flush()
    for field in fields:
        db.add(
            MappingTemplateField(
                template_id=template.id,
                canonical_field=field.canonical_field,
                aliases=field.aliases,
                expected_type=field.expected_type,
                required=field.required,
                position=field.position,
            )
        )
    record_event(
        db,
        request,
        "dataset.mapping_template.version_created",
        "success",
        actor_user_id=actor.user.id,
        details={
            "template_id": str(template.id),
            "previous_template_id": str(previous.id),
            "version": version,
        },
    )
    db.commit()
    return {
        "id": template.id,
        "code": template.code,
        "category": template.category,
        "name": template.name,
        "version": template.version,
        "fields": _template_fields(db, template.id),
    }


@router.get("/owners")
def list_dataset_owners(actor: OnboardedActor, db: DbSession) -> list[dict[str, str]]:
    _require(actor, "datasets:upload")
    return [
        {"id": str(user.id), "display_name": user.display_name, "email": user.email}
        for user in db.scalars(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.status == "active", Role.name == "Data Owner")
            .order_by(User.display_name)
        ).all()
    ]


@router.get("/datasets")
def list_datasets(
    actor: OnboardedActor,
    db: DbSession,
    query: str | None = Query(default=None, max_length=160),
    q: str | None = Query(default=None, max_length=160),
    category_id: UUID | None = None,
    category: str | None = Query(default=None, max_length=120),
    owner_id: UUID | None = None,
    owner: str | None = Query(default=None, max_length=200),
    sensitivity: str | None = None,
    quality_status: str | None = None,
    quality: str | None = Query(default=None, max_length=32),
    status: str | None = None,
    sort: str = Query(default="name", pattern=r"^(name|created_at|record_count)$"),
    order: str = Query(default="asc", pattern=r"^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> dict[str, object]:
    _require(actor, "datasets:view_approved")
    query = query or q
    quality_status = quality_status or quality
    statement = select(Dataset).where(*_catalogue_visibility(actor))
    if query:
        escaped = query.replace("%", "\\%").replace("_", "\\_")
        statement = statement.where(
            or_(Dataset.name.ilike(f"%{escaped}%"), Dataset.description.ilike(f"%{escaped}%"))
        )
    if category:
        try:
            category_id = category_id or UUID(category)
        except ValueError:
            category_id = category_id
    if category_id:
        statement = statement.where(Dataset.category_id == category_id)
    elif category:
        statement = statement.where(
            Dataset.category_id.in_(
                select(DatasetCategory.id).where(
                    or_(
                        DatasetCategory.code == category,
                        func.lower(DatasetCategory.name) == category.lower(),
                    )
                )
            )
        )
    if owner:
        try:
            owner_id = owner_id or UUID(owner)
        except ValueError:
            owner_id = owner_id
    if owner_id:
        statement = statement.where(Dataset.owner_user_id == owner_id)
    elif owner:
        escaped_owner = owner.replace("%", "\\%").replace("_", "\\_")
        statement = statement.where(
            Dataset.owner_user_id.in_(
                select(User.id).where(
                    or_(
                        User.display_name.ilike(f"%{escaped_owner}%"),
                        User.email.ilike(f"%{escaped_owner}%"),
                    )
                )
            )
        )
    if sensitivity:
        if sensitivity not in _SENSITIVITY_LEVELS:
            raise _error(422, "FILTER_INVALID", "Choose a valid sensitivity level.")
        statement = statement.where(Dataset.sensitivity == sensitivity)
    if quality_status:
        statement = statement.where(Dataset.quality_status == quality_status)
    if status:
        statement = statement.where(Dataset.lifecycle_status == status)
    total = int(db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
    sort_column = {
        "name": Dataset.name,
        "created_at": Dataset.created_at,
        "record_count": Dataset.record_count,
    }[sort]
    statement = statement.order_by(sort_column.desc() if order == "desc" else sort_column.asc())
    rows = db.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    category_names = (
        {
            item.id: item.name
            for item in db.scalars(
                select(DatasetCategory).where(
                    DatasetCategory.id.in_({row.category_id for row in rows})
                )
            ).all()
        }
        if rows
        else {}
    )
    owner_ids = {row.owner_user_id for row in rows}
    delegated_ids = (
        set(
            db.scalars(
                select(DataOwnerAssignment.dataset_id).where(
                    DataOwnerAssignment.dataset_id.in_([row.id for row in rows]),
                    DataOwnerAssignment.user_id == actor.user.id,
                    DataOwnerAssignment.active.is_(True),
                )
            )
        )
        if rows
        else set()
    )
    owner_names = (
        {
            item.id: item.display_name
            for item in db.scalars(select(User).where(User.id.in_(owner_ids))).all()
        }
        if owner_ids
        else {}
    )
    return {
        "items": [
            {
                "id": row.id,
                **_dataset_actions(actor, row, row.id in delegated_ids),
                "archived_at": row.archived_at,
                "name": row.name,
                "description": row.description,
                "category": category_names.get(row.category_id),
                "owner": owner_names.get(row.owner_user_id, "Assigned Data Owner"),
                "sensitivity": row.sensitivity,
                "quality_status": row.quality_status,
                "authorisation_status": row.authorisation_status,
                "lifecycle_status": row.lifecycle_status,
                "record_count": row.record_count,
                "worksheet_count": row.worksheet_count,
                "column_count": row.column_count,
                "extract_date": row.extract_date,
                "updated_at": row.updated_at,
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/my-datasets")
def list_my_datasets(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "datasets:upload")
    rows = db.scalars(
        select(Dataset)
        .where(or_(Dataset.created_by == actor.user.id, Dataset.owner_user_id == actor.user.id))
        .order_by(Dataset.updated_at.desc())
        .limit(200)
    ).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "authorisation_status": row.authorisation_status,
            "lifecycle_status": row.lifecycle_status,
            "quality_status": row.quality_status,
            "updated_at": row.updated_at,
        }
        for row in rows
    ]


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: UUID, actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    dataset = _dataset_or_404(db, dataset_id)
    if not _permission_to_view_dataset(actor, dataset, db):
        raise _error(404, "DATASET_NOT_FOUND", "The dataset could not be found.")
    category = db.get(DatasetCategory, dataset.category_id)
    owner = db.get(User, dataset.owner_user_id)
    purpose = db.get(DataPurpose, dataset.permitted_purpose_id)
    latest = db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.desc())
        .limit(1)
    )
    latest_authorisation = (
        db.get(DatasetAuthorisation, latest.authorisation_id)
        if latest and latest.authorisation_id
        else None
    )
    summary = {
        **_dataset_summary(dataset, category, owner, purpose, latest_authorisation),
        **_dataset_actions(actor, dataset, _assigned_owner(db, actor, dataset.id)),
        "archived_at": dataset.archived_at,
    }
    if not latest:
        return {
            "dataset": summary,
            "authorisation_evidence": _evidence_summary(db, latest_authorisation.id)
            if latest_authorisation
            else None,
            "versions": [],
            "worksheets": [],
            "columns": [],
            "profile": None,
        }
    file_row = db.scalar(select(DatasetFile).where(DatasetFile.dataset_version_id == latest.id))
    sheets = (
        db.scalars(
            select(DatasetWorksheet)
            .where(DatasetWorksheet.dataset_file_id == file_row.id if file_row else False)
            .order_by(DatasetWorksheet.sheet_index)
        ).all()
        if file_row
        else []
    )
    columns = db.scalars(
        select(DatasetColumn)
        .where(DatasetColumn.dataset_version_id == latest.id)
        .order_by(DatasetColumn.worksheet_id, DatasetColumn.position)
    ).all()
    profiles = (
        {
            item.dataset_column_id: item
            for item in db.scalars(
                select(ColumnProfile).where(
                    ColumnProfile.dataset_column_id.in_({col.id for col in columns})
                )
            ).all()
        }
        if columns
        else {}
    )
    dataset_profile = db.scalar(
        select(DatasetProfile).where(DatasetProfile.dataset_version_id == latest.id)
    )
    return {
        "dataset": summary,
        "authorisation_evidence": _evidence_summary(db, latest_authorisation.id)
        if latest_authorisation
        else None,
        "versions": [
            _version_payload(latest, db.get(User, latest.uploader_id), latest_authorisation)
        ],
        "worksheets": [_worksheet_payload(sheet) for sheet in sheets],
        "columns": [
            {
                "id": column.id,
                "worksheet_id": column.worksheet_id,
                "position": column.position,
                "original_name": column.original_name,
                "canonical_field_name": column.canonical_field_name,
                "inferred_type": column.inferred_type,
                "total_records": column.total_records,
                "missing_values": column.missing_values,
                "missing_percent": column.missing_percent,
                "distinct_count": column.distinct_count,
                "duplicate_values": column.duplicate_values,
                "minimum_value": column.minimum_value,
                "maximum_value": column.maximum_value,
                "numeric_mean": column.numeric_mean,
                "numeric_median": column.numeric_median,
                "sensitivity": column.sensitivity,
                "treatment": column.treatment,
                "profiling_flags": column.profiling_flags,
                "profile": {
                    "excel_errors": profiles[column.id].excel_errors,
                    "sensitivity_suggestions": profiles[column.id].sensitivity_suggestions,
                    "suppressed": profiles[column.id].suppressed,
                }
                if column.id in profiles
                else None,
            }
            for column in columns
        ],
        "profile": {
            "record_count": dataset_profile.record_count,
            "worksheet_count": dataset_profile.worksheet_count,
            "column_count": dataset_profile.column_count,
            "structural_status": dataset_profile.structural_status,
            "findings": dataset_profile.findings,
        }
        if dataset_profile
        else None,
    }


def _dataset_summary(
    dataset: Dataset,
    category: DatasetCategory | None,
    owner: User | None,
    purpose: DataPurpose | None = None,
    authorisation: DatasetAuthorisation | None = None,
) -> dict[str, object]:
    return {
        "id": dataset.id,
        "name": dataset.name,
        "description": dataset.description,
        "category": category.name if category else None,
        "category_id": dataset.category_id,
        "owner": owner.display_name if owner else "Assigned Data Owner",
        "owner_user_id": dataset.owner_user_id,
        "source_organisation": dataset.source_organisation,
        "source_description": dataset.source_description,
        "source_reference": dataset.source_reference,
        "permitted_purpose_id": dataset.permitted_purpose_id,
        "permitted_purpose_name": purpose.name if purpose else None,
        "lawful_basis": dataset.lawful_basis,
        "financial_year_id": dataset.financial_year_id,
        "reporting_period_id": dataset.reporting_period_id,
        "extract_date": dataset.extract_date,
        "authorisation": {
            "reference": authorisation.reference,
            "status": authorisation.status,
            "valid_from": authorisation.valid_from,
            "valid_until": authorisation.valid_until,
            "student_access": authorisation.student_access,
            "conditions": authorisation.conditions,
        }
        if authorisation
        else None,
        "sensitivity": dataset.sensitivity,
        "authorisation_status": dataset.authorisation_status,
        "lifecycle_status": dataset.lifecycle_status,
        "quality_status": dataset.quality_status,
        "record_count": dataset.record_count,
        "worksheet_count": dataset.worksheet_count,
        "column_count": dataset.column_count,
        "created_at": dataset.created_at,
        "updated_at": dataset.updated_at,
    }


def _version_payload(
    version: DatasetVersion, uploader: User | None, authorisation: DatasetAuthorisation | None
) -> dict[str, object]:
    return {
        "id": version.id,
        "version_number": version.version_number,
        "record_count": version.record_count,
        "uploader_id": version.uploader_id,
        "uploaded_by": uploader.display_name if uploader else None,
        "authorisation_status": authorisation.status if authorisation else None,
        "original_filename": version.original_filename,
        "file_size": version.file_size,
        "file_format": version.file_format,
        "sha256": version.sha256,
        "extract_date": version.extract_date,
        "uploaded_at": version.uploaded_at,
        "validation_status": version.validation_status,
        "publication_status": version.publication_status,
        "lifecycle_status": version.lifecycle_status,
    }


def _validate_draft_payload(payload: UploadDraftUpdate) -> None:
    section_fields = {
        "overview": {"name", "description", "category_id", "owner_user_id"},
        "source": {
            "source_organisation",
            "source_description",
            "source_reference",
            "extract_date",
            "financial_year_id",
            "reporting_period_id",
        },
        "authorisation": {
            "purpose_id",
            "lawful_basis",
            "reference",
            "student_access",
            "conditions",
            "valid_from",
            "valid_until",
            "evidence_required",
            "uploader_declaration",
            "synthetic_test_mode",
        },
        "mapping": {"template_id", "values"},
        "sensitivity": {"classifications", "treatments"},
    }
    if set(payload.draft_data) - set(section_fields):
        raise _error(422, "DRAFT_FIELDS_INVALID", "The draft contains fields that cannot be saved.")
    for section, values in payload.draft_data.items():
        if not isinstance(values, dict) or set(values) - section_fields[section]:
            raise _error(422, "DRAFT_FIELDS_INVALID", "The draft contains an unsupported field.")
        for key, value in values.items():
            if key in {"values", "classifications", "treatments"}:
                if not isinstance(value, dict) or len(value) > 10_000:
                    raise _error(422, "DRAFT_FIELDS_INVALID", "The draft field mapping is invalid.")
                if any(
                    not isinstance(map_key, str)
                    or len(map_key) > 200
                    or not isinstance(map_value, (str, type(None)))
                    or (isinstance(map_value, str) and len(map_value) > 120)
                    for map_key, map_value in value.items()
                ):
                    raise _error(422, "DRAFT_FIELDS_INVALID", "A saved field value is invalid.")
            elif value is not None and not isinstance(value, (str, bool)):
                raise _error(422, "DRAFT_FIELDS_INVALID", "A saved field value is invalid.")
            elif isinstance(value, str) and len(value) > 5000:
                raise _error(422, "DRAFT_FIELDS_INVALID", "A saved field value is too long.")


def _mapping_type_errors(
    sheets: list[dict[str, object]],
    mappings: dict[str, str | None],
    template_fields: list[dict[str, object]],
) -> list[str]:
    expected_types = {
        str(field["canonical_field"]): str(field.get("expected_type", "text"))
        for field in template_fields
    }
    column_types = {
        f"{sheet['worksheet_index']}:{column['position']}": str(column["inferred_type"])
        for sheet in sheets
        for column in sheet["columns"]
    }
    numeric_types = {"integer", "decimal", "percentage"}
    compatible = {
        "decimal": numeric_types,
        "identifier": {"identifier", "integer", "text"},
        "category": {"category", "text", "identifier"},
        "date": {"date", "datetime", "text"},
        "text": {"text", "category", "identifier", "date", "datetime"},
    }
    errors = []
    for source_key, target in mappings.items():
        if not target or target not in expected_types:
            continue
        actual = column_types.get(source_key)
        expected = expected_types[target]
        if actual and actual not in compatible.get(expected, {expected}):
            errors.append(
                f"The source column mapped to {target} has an incompatible inferred type."
            )
    return errors


@router.get("/datasets/{dataset_id}/lineage")
def get_dataset_lineage(
    dataset_id: UUID, actor: OnboardedActor, db: DbSession
) -> list[dict[str, object]]:
    dataset = _dataset_or_404(db, dataset_id)
    if not _permission_to_view_dataset(actor, dataset, db):
        raise _error(404, "DATASET_NOT_FOUND", "The dataset could not be found.")
    version_ids = select(DatasetVersion.id).where(DatasetVersion.dataset_id == dataset_id)
    rows = db.scalars(
        select(DatasetLineageNode)
        .where(DatasetLineageNode.dataset_version_id.in_(version_ids))
        .order_by(DatasetLineageNode.created_at)
    ).all()
    return [
        {
            "id": row.id,
            "parent_id": row.parent_id,
            "node_type": row.node_type,
            "label": row.label,
            "details": row.details,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/datasets/{dataset_id}/versions")
def get_dataset_versions(
    dataset_id: UUID, actor: OnboardedActor, db: DbSession
) -> list[dict[str, object]]:
    dataset = _dataset_or_404(db, dataset_id)
    if not _permission_to_view_dataset(actor, dataset, db):
        raise _error(404, "DATASET_NOT_FOUND", "The dataset could not be found.")
    versions = db.execute(
        select(DatasetVersion, User, DatasetAuthorisation)
        .outerjoin(User, User.id == DatasetVersion.uploader_id)
        .outerjoin(DatasetAuthorisation, DatasetAuthorisation.id == DatasetVersion.authorisation_id)
        .where(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.desc())
    ).all()
    return [
        _version_payload(version, uploader, authorisation)
        for version, uploader, authorisation in versions
    ]


@router.post("/uploads", status_code=201)
def create_upload(
    payload: UploadCreate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", min_length=8, max_length=80
    ),
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    settings = get_settings()
    if not idempotency_key or not re.fullmatch(r"[A-Za-z0-9._:-]{8,80}", idempotency_key):
        raise _error(422, "IDEMPOTENCY_KEY_REQUIRED", "Send a valid Idempotency-Key header.")
    filename = _safe_filename(payload.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise _error(422, "FILE_TYPE_UNSUPPORTED", "Only .xlsx and .csv files are supported.")
    if payload.file_size > settings.max_upload_bytes:
        raise _error(413, "FILE_TOO_LARGE", "The selected file exceeds the 100 MiB upload limit.")
    if payload.dataset_id:
        _version_target(db, actor, payload.dataset_id)
    existing = db.scalar(
        select(UploadSession).where(
            UploadSession.uploader_id == actor.user.id,
            UploadSession.idempotency_key == idempotency_key,
        )
    )
    if existing:
        if (
            existing.total_size != payload.file_size
            or existing.original_filename != filename
            or existing.expected_sha256 != (payload.sha256.lower() if payload.sha256 else None)
            or existing.target_dataset_id != payload.dataset_id
        ):
            raise _error(
                409,
                "IDEMPOTENCY_CONFLICT",
                "This idempotency key was already used for a different upload.",
            )
        return _upload_payload(db, existing)
    chunk_size = min(settings.upload_chunk_bytes, settings.max_upload_bytes)
    session = UploadSession(
        uploader_id=actor.user.id,
        target_dataset_id=payload.dataset_id,
        original_filename=filename,
        file_format=suffix[1:],
        content_type="text/csv"
        if suffix == ".csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        total_size=payload.file_size,
        expected_sha256=payload.sha256.lower() if payload.sha256 else None,
        total_chunks=math.ceil(payload.file_size / chunk_size),
        chunk_size=chunk_size,
        status="created",
        current_step=1,
        draft_data={},
        idempotency_key=idempotency_key,
        expires_at=datetime.now(UTC) + timedelta(hours=settings.upload_session_hours),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    record_event(
        db,
        request,
        "dataset.upload.started",
        "success",
        actor_user_id=actor.user.id,
        details={
            "upload_id": str(session.id),
            "file_format": session.file_format,
            "file_size": session.total_size,
        },
    )
    db.commit()
    return _upload_payload(db, session)


@router.get("/uploads")
def list_uploads(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "datasets:upload")
    sessions = db.scalars(
        select(UploadSession)
        .where(UploadSession.uploader_id == actor.user.id)
        .order_by(UploadSession.updated_at.desc())
        .limit(50)
    ).all()
    return [_upload_payload(db, session) for session in sessions]


@router.get("/uploads/{upload_id}")
def get_upload(upload_id: UUID, actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "datasets:upload")
    return _upload_payload(db, _upload(db, upload_id, actor.user.id))


@router.delete("/uploads/{upload_id}")
def cancel_upload(
    upload_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status in {"submitted", "cancelled", "expired"}:
        raise _error(409, "UPLOAD_CANNOT_CANCEL", "This upload can no longer be cancelled.")
    storage = get_storage_service()
    keys = [
        item.storage_key
        for item in db.scalars(
            select(UploadChunk).where(UploadChunk.upload_session_id == session.id)
        ).all()
    ]
    dataset_file = db.scalar(select(DatasetFile).where(DatasetFile.upload_session_id == session.id))
    if dataset_file:
        keys.append(dataset_file.storage_key)
        db.query(FileScanResult).filter(FileScanResult.dataset_file_id == dataset_file.id).delete(
            synchronize_session=False
        )
        db.query(DatasetWorksheet).filter(
            DatasetWorksheet.dataset_file_id == dataset_file.id
        ).delete(synchronize_session=False)
        db.delete(dataset_file)
    evidence = (session.draft_data or {}).get("evidence")
    if isinstance(evidence, dict) and isinstance(evidence.get("storage_key"), str):
        keys.append(evidence["storage_key"])
    db.query(UploadChunk).filter(UploadChunk.upload_session_id == session.id).delete(
        synchronize_session=False
    )
    session.status = "cancelled"
    session.draft_data = {}
    db.commit()
    for key in keys:
        storage.delete(key)
    record_event(
        db,
        request,
        "dataset.upload.cancelled",
        "success",
        actor_user_id=actor.user.id,
        details={"upload_id": str(session.id)},
    )
    db.commit()
    return {"id": session.id, "status": session.status, "cancelled": True}


@router.put("/uploads/{upload_id}/chunks/{chunk_index}")
async def put_upload_chunk(
    upload_id: UUID,
    chunk_index: int,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    chunk_sha256: str | None = Header(
        default=None, alias="X-Chunk-SHA256", pattern=r"^[0-9a-fA-F]{64}$"
    ),
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status not in {"created", "uploading"}:
        raise _error(409, "UPLOAD_STATE_INVALID", "This upload no longer accepts file chunks.")
    if chunk_index < 0 or chunk_index >= session.total_chunks:
        raise _error(
            422, "CHUNK_INDEX_INVALID", "The requested chunk number is outside this upload."
        )
    expected_size = min(session.chunk_size, session.total_size - chunk_index * session.chunk_size)
    digest = hashlib.sha256()
    size = 0
    with tempfile.NamedTemporaryFile(prefix="chieta-chunk-", delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            async for part in request.stream():
                size += len(part)
                if size > expected_size:
                    raise _error(413, "CHUNK_TOO_LARGE", "The chunk exceeds its expected size.")
                digest.update(part)
                temporary.write(part)
            temporary.flush()
        except BaseException:
            temp_path.unlink(missing_ok=True)
            raise
    try:
        if size != expected_size:
            raise _error(
                422, "CHUNK_SIZE_MISMATCH", "The chunk size does not match its expected size."
            )
        actual_hash = digest.hexdigest()
        if chunk_sha256 and actual_hash != chunk_sha256.lower():
            raise _error(
                422,
                "CHUNK_CHECKSUM_MISMATCH",
                "The chunk checksum does not match the received data.",
            )
        existing = db.scalar(
            select(UploadChunk).where(
                UploadChunk.upload_session_id == session.id,
                UploadChunk.chunk_index == chunk_index,
            )
        )
        if existing:
            if existing.sha256 == actual_hash and existing.chunk_size == size:
                return {"chunk_index": chunk_index, "received": True, "idempotent": True}
            raise _error(
                409,
                "CHUNK_ALREADY_RECEIVED",
                "This chunk already exists with different content.",
            )
        key = f"uploads/{session.id}/chunks/{chunk_index:08d}/{actual_hash}"
        await anyio.to_thread.run_sync(get_storage_service().store_path, temp_path, key)
        db.add(
            UploadChunk(
                upload_session_id=session.id,
                chunk_index=chunk_index,
                chunk_size=size,
                sha256=actual_hash,
                storage_key=key,
            )
        )
        session.status = "uploading"
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        winning_chunk = db.scalar(
            select(UploadChunk).where(
                UploadChunk.upload_session_id == session.id,
                UploadChunk.chunk_index == chunk_index,
            )
        )
        if not winning_chunk or winning_chunk.storage_key != key:
            get_storage_service().delete(key)
        raise _error(
            409, "CHUNK_ALREADY_RECEIVED", "This chunk was uploaded by another request."
        ) from exc
    except StorageError as exc:
        db.rollback()
        raise _error(
            503, "STORAGE_UNAVAILABLE", "The upload storage is temporarily unavailable."
        ) from exc
    finally:
        temp_path.unlink(missing_ok=True)
    return {"chunk_index": chunk_index, "received": True, "idempotent": False}


@router.post("/uploads/{upload_id}/complete")
def complete_upload(
    upload_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status in {"scanned", "profiled"}:
        return _upload_payload(db, session)
    if session.status not in {"uploading", "created"}:
        raise _error(
            409, "UPLOAD_STATE_INVALID", "This upload cannot be completed in its current state."
        )
    chunks = db.scalars(
        select(UploadChunk)
        .where(UploadChunk.upload_session_id == session.id)
        .order_by(UploadChunk.chunk_index)
    ).all()
    if len(chunks) != session.total_chunks or [item.chunk_index for item in chunks] != list(
        range(session.total_chunks)
    ):
        raise _error(
            409, "UPLOAD_INCOMPLETE", "Upload every file chunk before completing the upload."
        )
    digest = hashlib.sha256()
    size = 0
    storage = get_storage_service()
    with tempfile.TemporaryDirectory(prefix="chieta-upload-") as temporary_directory:
        assembled = Path(temporary_directory) / session.original_filename
        with assembled.open("wb") as destination:
            for item in chunks:
                with storage.open(item.storage_key) as source:
                    while data := source.read(1024 * 1024):
                        destination.write(data)
                        digest.update(data)
                        size += len(data)
        if size != session.total_size or (
            session.expected_sha256 and digest.hexdigest() != session.expected_sha256
        ):
            session.status = "failed"
            db.commit()
            raise _error(
                422,
                "FILE_CHECKSUM_MISMATCH",
                "The completed file does not match its declared size or checksum.",
            )
        try:
            detected_format = validate_upload_file(
                assembled, session.original_filename, get_settings().max_upload_bytes
            )
        except FileValidationError as exc:
            session.status = "failed"
            db.commit()
            raise _error(422, exc.code, str(exc)) from exc
        file_key = f"quarantine/uploads/{session.id}/{digest.hexdigest()}.{detected_format}"
        storage.store_path(assembled, file_key)
    dataset_file = DatasetFile(
        upload_session_id=session.id,
        original_filename=session.original_filename,
        file_size=size,
        file_format=detected_format,
        content_type=session.content_type,
        sha256=digest.hexdigest(),
        storage_key=file_key,
        storage_zone="quarantine",
        uploaded_by=actor.user.id,
    )
    db.add(dataset_file)
    db.flush()
    _scan_and_discover(db, session, dataset_file)
    db.commit()
    record_event(
        db,
        request,
        "dataset.upload.scanned",
        "success" if session.status == "scanned" else session.status,
        actor_user_id=actor.user.id,
        details={"upload_id": str(session.id), "scan_status": session.status},
    )
    db.commit()
    return _upload_payload(db, session)


@router.post("/uploads/{upload_id}/retry-scan")
def retry_scan(
    upload_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status not in {"scan_unavailable", "scan_failed"}:
        raise _error(
            409,
            "UPLOAD_STATE_INVALID",
            "Only an upload waiting for a malware scan can be scanned again.",
        )
    dataset_file = db.scalar(select(DatasetFile).where(DatasetFile.upload_session_id == session.id))
    if not dataset_file:
        raise _error(404, "UPLOAD_FILE_NOT_FOUND", "The quarantined file could not be found.")
    _scan_and_discover(db, session, dataset_file)
    db.commit()
    record_event(
        db,
        request,
        "dataset.upload.scan_retried",
        session.status,
        actor_user_id=actor.user.id,
        details={"upload_id": str(session.id), "scan_status": session.status},
    )
    db.commit()
    return _upload_payload(db, session)


@router.put("/uploads/{upload_id}/draft")
def save_upload_draft(
    upload_id: UUID,
    payload: UploadDraftUpdate,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status not in {"scanned", "profiled"}:
        raise _error(409, "UPLOAD_NOT_READY", "Complete the file checks before saving this draft.")
    _validate_draft_payload(payload)
    if len(json.dumps(payload.draft_data, ensure_ascii=False)) > 24_000:
        raise _error(
            413, "DRAFT_TOO_LARGE", "The draft is larger than the permitted metadata limit."
        )
    existing = db.scalar(select(UploadDraft).where(UploadDraft.upload_session_id == session.id))
    if existing:
        existing.current_step = payload.current_step
        existing.draft_data = payload.draft_data
    else:
        db.add(
            UploadDraft(
                upload_session_id=session.id,
                owner_user_id=actor.user.id,
                current_step=payload.current_step,
                draft_data=payload.draft_data,
            )
        )
    session.current_step = payload.current_step
    server_fields = {
        key: value
        for key, value in (session.draft_data or {}).items()
        if key in {"profile", "evidence"}
    }
    session.draft_data = {**server_fields, **payload.draft_data}
    db.commit()
    result = _upload_payload(db, session)
    result["saved"] = True
    return result


@router.put("/uploads/{upload_id}/worksheets")
def select_worksheets(
    upload_id: UUID,
    payload: WorksheetSelection,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status not in {"scanned", "profiled"}:
        raise _error(
            409,
            "UPLOAD_NOT_SCANNED",
            "The file must pass malware scanning before worksheet review.",
        )
    if len(payload.selected_sheet_indexes) != len(set(payload.selected_sheet_indexes)):
        raise _error(422, "WORKSHEET_SELECTION_INVALID", "Select each worksheet no more than once.")
    dataset_file = db.scalar(select(DatasetFile).where(DatasetFile.upload_session_id == session.id))
    worksheets = (
        db.scalars(
            select(DatasetWorksheet)
            .where(DatasetWorksheet.dataset_file_id == dataset_file.id)
            .order_by(DatasetWorksheet.sheet_index)
        ).all()
        if dataset_file
        else []
    )
    by_index = {sheet.sheet_index: sheet for sheet in worksheets}
    if not set(payload.selected_sheet_indexes).issubset(by_index):
        raise _error(
            422,
            "WORKSHEET_SELECTION_INVALID",
            "The selection includes a worksheet not found in the file.",
        )
    for sheet in worksheets:
        sheet.selected = sheet.sheet_index in payload.selected_sheet_indexes
        if sheet.selected:
            if sheet.processing_status == "empty" or not sheet.column_count:
                raise _error(422, "WORKSHEET_EMPTY", "Select a worksheet that contains a header.")
            header_row = payload.header_rows.get(sheet.sheet_index, sheet.header_row or 1)
            if not 1 <= header_row <= max(1, sheet.row_count):
                raise _error(
                    422,
                    "HEADER_ROW_INVALID",
                    "A header row must be within the worksheet row count.",
                )
            sheet.header_row = header_row
            sheet.processing_status = "selected"
        else:
            sheet.processing_status = "excluded"
    with tempfile.TemporaryDirectory(prefix="chieta-profile-") as temporary_directory:
        local_path = Path(temporary_directory) / session.original_filename
        _copy_stored_file(dataset_file.storage_key, local_path)
        profile = profile_file(
            local_path,
            session.file_format,
            session.original_filename,
            payload.selected_sheet_indexes,
            {sheet.sheet_index: sheet.header_row for sheet in worksheets if sheet.selected},
        )
    # Persist structure and aggregates only. Cell contents and sample values stay transient.
    sanitized_sheets = []
    for sheet_data in profile["sheets"]:
        sanitized_columns = []
        for column in sheet_data["columns"]:
            suggestions = list(column["sensitivity_suggestions"])
            if suggestions:
                column["minimum_value"] = None
                column["maximum_value"] = None
                column["numeric_mean"] = None
                column["numeric_median"] = None
            sanitized_columns.append(column)
        sanitized_sheets.append(
            {
                **sheet_data,
                "excel_error_cells": sheet_data["excel_error_cells"][:500],
                "columns": sanitized_columns,
            }
        )
    profile["sheets"] = sanitized_sheets
    session.draft_data = {**(session.draft_data or {}), "profile": profile}
    session.current_step = 3
    session.status = "profiled"
    db.commit()
    record_event(
        db,
        request,
        "dataset.profile.completed",
        str(profile["structural_status"]),
        actor_user_id=actor.user.id,
        details={
            "upload_id": str(session.id),
            "worksheet_count": int(profile["worksheet_count"]),
            "column_count": int(profile["column_count"]),
        },
    )
    db.commit()
    return {"worksheets": [_worksheet_payload(sheet) for sheet in worksheets], "profile": profile}


@router.get("/uploads/{upload_id}/mapping-suggestions")
def get_mapping_suggestions(
    upload_id: UUID,
    actor: OnboardedActor,
    db: DbSession,
    template_id: UUID,
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id)
    profile = (session.draft_data or {}).get("profile")
    if session.status != "profiled" or not isinstance(profile, dict):
        raise _error(
            409, "PROFILE_REQUIRED", "Profile the selected worksheets before mapping columns."
        )
    fields = _template_fields(db, template_id)
    return {
        "template_id": template_id,
        "sheets": [
            {
                "worksheet_index": sheet["worksheet_index"],
                "mappings": suggest_mappings(sheet["columns"], fields),
            }
            for sheet in profile.get("sheets", [])
        ],
    }


@router.post("/uploads/{upload_id}/authorisation-evidence")
async def upload_authorisation_evidence(
    upload_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    filename: str = Query(min_length=5, max_length=255),
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    if session.status not in {"scanned", "profiled"}:
        raise _error(
            409, "UPLOAD_NOT_READY", "Evidence can only be attached to an active, scanned draft."
        )
    filename = _safe_filename(filename)
    if Path(filename).suffix.lower() != ".pdf":
        raise _error(422, "EVIDENCE_TYPE_INVALID", "Authorisation evidence must be a PDF file.")
    digest = hashlib.sha256()
    size = 0
    with tempfile.NamedTemporaryFile(prefix="chieta-evidence-", delete=False) as temporary:
        local_path = Path(temporary.name)
        try:
            async for part in request.stream():
                size += len(part)
                if size > _MAX_EVIDENCE_BYTES:
                    raise _error(413, "EVIDENCE_TOO_LARGE", "Evidence PDFs may not exceed 10 MiB.")
                digest.update(part)
                temporary.write(part)
            temporary.flush()
        except BaseException:
            local_path.unlink(missing_ok=True)
            raise
    try:
        if size < 8:
            raise _error(422, "EVIDENCE_INVALID", "The evidence file is empty or incomplete.")
        with local_path.open("rb") as source:
            if source.read(5) != b"%PDF-":
                raise _error(
                    422, "EVIDENCE_INVALID", "The evidence file is not a valid PDF document."
                )
        scan = await anyio.to_thread.run_sync(MalwareScanner().scan, local_path)
        if scan.status != "passed":
            raise _error(
                503 if scan.status == "unavailable" else 422,
                "EVIDENCE_SCAN_REQUIRED",
                "The evidence PDF could not pass the configured malware scan.",
            )
        key = f"quarantine/evidence/{session.id}/{uuid4()}.pdf"
        await anyio.to_thread.run_sync(get_storage_service().store_path, local_path, key)
        old_evidence = (session.draft_data or {}).get("evidence")
        session.draft_data = {
            **(session.draft_data or {}),
            "evidence": {
                "storage_key": key,
                "filename": filename,
                "file_size": size,
                "sha256": digest.hexdigest(),
                "scan_status": scan.status,
            },
        }
        db.commit()
        if isinstance(old_evidence, dict) and isinstance(old_evidence.get("storage_key"), str):
            get_storage_service().delete(old_evidence["storage_key"])
    finally:
        local_path.unlink(missing_ok=True)
    return {"filename": filename, "file_size": size, "scan_status": scan.status, "uploaded": True}


@router.post("/uploads/{upload_id}/submit", status_code=201)
def submit_upload(
    upload_id: UUID,
    payload: UploadSubmission,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", min_length=8, max_length=80
    ),
) -> dict[str, object]:
    _require(actor, "datasets:upload")
    if not idempotency_key or not re.fullmatch(r"[A-Za-z0-9._:-]{8,80}", idempotency_key):
        raise _error(422, "IDEMPOTENCY_KEY_REQUIRED", "Send a valid Idempotency-Key header.")
    session = _upload(db, upload_id, actor.user.id, lock=True)
    existing_version = None
    if session.status == "submitted":
        existing_version = db.scalar(
            select(DatasetVersion)
            .join(DatasetFile, DatasetFile.dataset_version_id == DatasetVersion.id)
            .where(DatasetFile.upload_session_id == session.id)
        )
    if existing_version:
        dataset = db.get(Dataset, existing_version.dataset_id)
        return {
            "dataset_id": dataset.id,
            "version_id": existing_version.id,
            "version_number": existing_version.version_number,
            "authorisation_status": dataset.authorisation_status,
            "idempotent": True,
        }
    if session.status != "profiled":
        raise _error(
            409,
            "UPLOAD_NOT_PROFILED",
            "Complete worksheet selection and profiling before submission.",
        )
    settings = get_settings()
    synthetic_test_requested = payload.conditions.startswith(SYNTHETIC_TEST_MARKER)
    if synthetic_test_requested and not (
        settings.environment == "development" and settings.synthetic_test_submissions_enabled
    ):
        raise _error(
            403,
            "SYNTHETIC_TEST_MODE_DISABLED",
            "Synthetic test submissions are not enabled for this development server.",
        )
    if not synthetic_test_requested and (
        payload.valid_until < payload.valid_from or payload.valid_until < date.today()
    ):
        raise _error(
            422,
            "AUTHORISATION_DATES_INVALID",
            "The authorisation validity dates are invalid or expired.",
        )
    if not synthetic_test_requested and not payload.uploader_declaration:
        raise _error(
            422,
            "UPLOADER_DECLARATION_REQUIRED",
            "Confirm that the authorised Data Owner supplied this extract and that it is complete "
            "for the reporting period.",
        )
    if (
        payload.lawful_basis not in _LAWFUL_BASES
        or payload.student_access not in _STUDENT_ACCESS
        or (synthetic_test_requested and payload.lawful_basis != "not_applicable")
    ):
        raise _error(
            422,
            "AUTHORISATION_FIELDS_INVALID",
            "Choose an approved lawful basis and student access level.",
        )
    category = db.get(DatasetCategory, payload.category_id)
    purpose = db.get(DataPurpose, payload.purpose_id)
    if not category or not category.active:
        raise _error(422, "CATEGORY_UNAVAILABLE", "Choose an active dataset category.")
    if not purpose or not purpose.active or not purpose.approved:
        raise _error(422, "PURPOSE_UNAVAILABLE", "Choose an approved data purpose.")
    owner = db.get(User, payload.owner_user_id)
    if not owner or owner.status != "active" or not _owner_is_data_owner(db, owner.id):
        raise _error(422, "OWNER_INVALID", "Choose an active user assigned the Data Owner role.")
    if owner.id == actor.user.id and not settings.allow_owner_self_authorisation:
        raise _error(
            422,
            "SELF_AUTHORISATION_NOT_CONFIGURED",
            "Choose a different Data Owner until CHIETA has approved self-authorisation rules.",
        )
    if not payload.financial_year_id or not payload.reporting_period_id:
        raise _error(
            422,
            "REPORTING_PERIOD_REQUIRED",
            "Choose the financial year and reporting period for this extract.",
        )
    financial_year = db.get(FinancialYear, payload.financial_year_id)
    if not financial_year or not financial_year.enabled:
        raise _error(422, "FINANCIAL_YEAR_INVALID", "Choose a valid financial year.")
    if financial_year:
        try:
            latest_validity = financial_year.ends_at.replace(year=financial_year.ends_at.year + 1)
        except ValueError:
            latest_validity = financial_year.ends_at.replace(
                year=financial_year.ends_at.year + 1, day=28
            )
        if not synthetic_test_requested and payload.valid_until > latest_validity:
            raise _error(
                422,
                "AUTHORISATION_VALIDITY_EXCEEDED",
                "Authorisation cannot extend beyond one year after the financial year ends.",
            )
    period = db.get(ReportingPeriod, payload.reporting_period_id)
    if not period or period.financial_year_id != financial_year.id:
        raise _error(
            422,
            "REPORTING_PERIOD_INVALID",
            "Choose a reporting period within the selected financial year.",
        )
    draft = session.draft_data or {}
    profile = draft.get("profile")
    if not isinstance(profile, dict) or not profile.get("sheets"):
        raise _error(
            409, "PROFILE_REQUIRED", "Select and profile at least one worksheet before submission."
        )
    file_record = db.scalar(select(DatasetFile).where(DatasetFile.upload_session_id == session.id))
    if not file_record:
        raise _error(
            409, "UPLOAD_FILE_NOT_FOUND", "The scanned upload file is no longer available."
        )
    fixture_hash_is_known = is_known_synthetic_fixture(file_record.sha256)
    # The machine-local registry is an explicit, hash-scoped opt-in for this
    # development workbook. Its synthetic test checkbox is the purpose consent;
    # production and all unregistered files still require the canonical purpose.
    locally_registered_fixture = file_record.sha256 in local_synthetic_fixture_hashes()
    synthetic_test_mode = bool(
        synthetic_test_requested
        and fixture_hash_is_known
        and (purpose.code == "synthetic_development_qa" or locally_registered_fixture)
    )
    if synthetic_test_requested and not synthetic_test_mode:
        if not fixture_hash_is_known:
            detail = "This workbook hash is not registered as a synthetic development fixture."
        else:
            detail = "Choose the Synthetic development validation purpose for this test fixture."
        raise _error(
            403,
            "SYNTHETIC_TEST_FIXTURE_REQUIRED",
            detail,
        )
    if synthetic_test_mode:
        valid_from = date.today()
        valid_until = min(valid_from + timedelta(days=30), latest_validity)
        if valid_until < valid_from:
            raise _error(
                422,
                "SYNTHETIC_TEST_PERIOD_UNAVAILABLE",
                "The selected financial year has no remaining synthetic test window.",
            )
        lawful_basis = "not_applicable"
        authorisation_reference = f"SYNTHETIC-DEV-TEST-{file_record.sha256[:12]}"
        authorisation_conditions = (
            f"{SYNTHETIC_TEST_MARKER} This request exercises the workflow with a "
            "hash-verified synthetic fixture. "
            "It is not operational data, legal authorisation, or evidence of approval. "
            f"{payload.conditions[len(SYNTHETIC_TEST_MARKER) :].strip()}"
        ).strip()
        dataset_name = f"[SYNTHETIC TEST ONLY] {payload.name}"[:240]
        dataset_description = (
            "Synthetic development workflow test; not operational CHIETA data or authorisation.\n"
            f"{payload.description}"
        )[:5000]
    else:
        valid_from = payload.valid_from
        valid_until = payload.valid_until
        lawful_basis = payload.lawful_basis
        authorisation_reference = payload.reference
        authorisation_conditions = payload.conditions
        dataset_name = payload.name
        dataset_description = payload.description
    selected = db.scalars(
        select(DatasetWorksheet).where(
            DatasetWorksheet.dataset_file_id == file_record.id, DatasetWorksheet.selected.is_(True)
        )
    ).all()
    if not selected:
        raise _error(
            409, "WORKSHEET_SELECTION_REQUIRED", "Select at least one worksheet before submission."
        )
    if not synthetic_test_mode and not (draft.get("evidence", {}).get("scan_status") == "passed"):
        raise _error(
            422,
            "AUTHORISATION_EVIDENCE_REQUIRED",
            "Upload a clean, scanned authorisation evidence PDF before submission.",
        )
    template_fields = _template_fields(db, payload.mapping_template_id)
    source_keys = {
        f"{sheet['worksheet_index']}:{column['position']}"
        for sheet in profile["sheets"]
        for column in sheet["columns"]
    }
    source_groups = {
        f"{sheet['worksheet_index']}:{column['position']}": str(sheet["worksheet_name"])
        for sheet in profile["sheets"]
        for column in sheet["columns"]
    }
    summary_groups = {
        str(sheet["worksheet_name"])
        for sheet in profile["sheets"]
        if is_summary_worksheet(str(sheet["worksheet_name"]))
    }
    if template_fields:
        mapping_errors = validate_mappings(
            payload.mappings,
            source_keys,
            template_fields,
            satisfied_required_fields={"financial_year", "reporting_period"},
            source_groups=source_groups,
            summary_groups=summary_groups,
        )
        # Profiling infers one advisory type from sampled cells, while these
        # explicitly hash-registered synthetic workbooks may mix formulas,
        # blanks and display labels in otherwise numeric APP columns. Keep the
        # structural mapping checks, then let the APP parser and validation run
        # report row-level values for this development-only path.
        if not synthetic_test_mode:
            mapping_errors.extend(
                _mapping_type_errors(profile["sheets"], payload.mappings, template_fields)
            )
        if mapping_errors:
            raise _error(422, "MAPPING_VALIDATION_FAILED", " ".join(mapping_errors))
    if (
        set(payload.mappings) - source_keys
        or set(payload.treatments) - source_keys
        or set(payload.classifications) - source_keys
    ):
        raise _error(
            422,
            "COLUMN_SELECTION_INVALID",
            "A mapping, classification, or treatment refers to a missing column.",
        )
    classifications = payload.classifications
    treatments = payload.treatments
    if synthetic_test_mode:
        classifications = {key: "internal" for key in source_keys}
        treatments = {key: "review" for key in source_keys}
    if any(value not in _TREATMENTS for value in treatments.values()):
        raise _error(422, "TREATMENT_INVALID", "Choose a supported treatment for each column.")
    if any(value not in _SENSITIVITY_LEVELS for value in classifications.values()):
        raise _error(
            422,
            "SENSITIVITY_INVALID",
            "Choose a supported sensitivity classification for each column.",
        )
    if set(classifications) != source_keys or set(treatments) != source_keys:
        raise _error(
            422,
            "COLUMN_TREATMENT_INCOMPLETE",
            "Classify each selected column and choose its treatment before submission.",
        )
    if any(value == "unclassified" for value in classifications.values()):
        raise _error(
            422,
            "SENSITIVITY_UNCLASSIFIED",
            "Choose a sensitivity level for every selected column.",
        )
    if session.target_dataset_id:
        dataset = _version_target(db, actor, session.target_dataset_id)
        if dataset.owner_user_id != owner.id:
            raise _error(
                422,
                "DATASET_OWNER_MISMATCH",
                "A new version must retain the existing dataset Data Owner.",
            )
        version_number = (
            int(
                db.scalar(
                    select(func.max(DatasetVersion.version_number)).where(
                        DatasetVersion.dataset_id == dataset.id
                    )
                )
                or 0
            )
            + 1
        )
        previous_version = db.scalar(
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.desc())
            .limit(1)
        )
        dataset.authorisation_status = "pending"
        dataset.name = dataset_name
        dataset.description = dataset_description
        dataset.category_id = category.id
        dataset.source_organisation = payload.source_organisation
        dataset.source_description = payload.source_description
        dataset.source_reference = payload.source_reference
        dataset.permitted_purpose_id = purpose.id
        dataset.lawful_basis = lawful_basis
        dataset.financial_year_id = payload.financial_year_id
        dataset.reporting_period_id = payload.reporting_period_id
        dataset.extract_date = payload.extract_date
        db.query(DatasetAccessGrant).filter(
            DatasetAccessGrant.dataset_id == dataset.id,
            DatasetAccessGrant.revoked_at.is_(None),
        ).update({DatasetAccessGrant.revoked_at: datetime.now(UTC)}, synchronize_session=False)
    else:
        dataset = Dataset(
            name=dataset_name,
            description=dataset_description,
            category_id=category.id,
            owner_user_id=owner.id,
            steward_user_id=payload.steward_user_id,
            source_organisation=payload.source_organisation,
            source_description=payload.source_description,
            source_reference=payload.source_reference,
            permitted_purpose_id=purpose.id,
            lawful_basis=lawful_basis,
            sensitivity="unclassified",
            financial_year_id=payload.financial_year_id,
            reporting_period_id=payload.reporting_period_id,
            extract_date=payload.extract_date,
            record_count=int(profile.get("record_count", 0)),
            worksheet_count=len(selected),
            column_count=sum(int(sheet.get("column_count", 0)) for sheet in profile["sheets"]),
            lifecycle_status="draft",
            authorisation_status="pending",
            quality_status=str(profile.get("structural_status", "not_assessed")),
            created_by=actor.user.id,
        )
        db.add(dataset)
        db.flush()
        db.add(
            DataOwnerAssignment(
                dataset_id=dataset.id,
                user_id=owner.id,
                assignment_type="owner",
                assigned_by=actor.user.id,
                active=True,
            )
        )
        version_number = 1
        previous_version = None
    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=version_number,
        previous_version_id=previous_version.id if previous_version else None,
        financial_year_id=payload.financial_year_id,
        reporting_period_id=payload.reporting_period_id,
        original_filename=file_record.original_filename,
        file_size=file_record.file_size,
        file_format=file_record.file_format,
        sha256=file_record.sha256,
        storage_key=file_record.storage_key,
        uploader_id=actor.user.id,
        extract_date=payload.extract_date,
        worksheet_count=len(selected),
        record_count=int(profile.get("record_count", 0)),
        mapping_template_id=payload.mapping_template_id,
        mapping_template_version=db.get(MappingTemplate, payload.mapping_template_id).version
        if payload.mapping_template_id
        else None,
        validation_status=str(profile.get("structural_status", "not_assessed")),
        publication_status="draft",
        lifecycle_status="pending_authorisation",
        idempotency_key=idempotency_key,
    )
    db.add(version)
    db.flush()
    file_record.dataset_version_id = version.id
    authorisation = DatasetAuthorisation(
        dataset_id=dataset.id,
        requester_id=actor.user.id,
        owner_user_id=owner.id,
        purpose_id=purpose.id,
        lawful_basis=lawful_basis,
        reference=authorisation_reference,
        student_access=payload.student_access,
        conditions=authorisation_conditions,
        valid_from=valid_from,
        valid_until=valid_until,
        status="pending",
    )
    db.add(authorisation)
    db.flush()
    version.authorisation_id = authorisation.id
    findings: list[dict[str, object]] = []
    classification_rank = {name: index for index, name in enumerate(_SENSITIVITY_LEVELS)}
    overall_sensitivity = "unclassified"
    columns_by_key: dict[str, DatasetColumn] = {}
    sheets_by_index = {sheet.sheet_index: sheet for sheet in selected}
    for sheet_data in profile["sheets"]:
        sheet_index = int(sheet_data["worksheet_index"])
        worksheet = sheets_by_index.get(sheet_index)
        if not worksheet:
            continue
        for column_data in sheet_data["columns"]:
            position = int(column_data["position"])
            key = f"{sheet_index}:{position}"
            classification = classifications.get(key, "unclassified")
            treatment = treatments.get(key, "review")
            if classification_rank[classification] > classification_rank[overall_sensitivity]:
                overall_sensitivity = classification
            suggestions = list(column_data.get("sensitivity_suggestions", []))
            suppressed = bool(suggestions) or classification in {
                "restricted",
                "highly_restricted",
            }
            column = DatasetColumn(
                dataset_version_id=version.id,
                worksheet_id=worksheet.id,
                position=position,
                original_name=str(column_data.get("original_name", f"Column {position}"))[:240],
                canonical_field_name=payload.mappings.get(key),
                inferred_type=str(column_data.get("inferred_type", "text"))[:32],
                total_records=int(column_data.get("total_records", 0)),
                missing_values=int(column_data.get("missing_values", 0)),
                missing_percent=float(column_data.get("missing_percent", 0)),
                distinct_count=int(column_data.get("distinct_count", 0)),
                duplicate_values=int(column_data.get("duplicate_values", 0)),
                minimum_value=None
                if suppressed or column_data.get("minimum_value") is None
                else str(column_data["minimum_value"])[:500],
                maximum_value=None
                if suppressed or column_data.get("maximum_value") is None
                else str(column_data["maximum_value"])[:500],
                numeric_mean=None if suppressed else column_data.get("numeric_mean"),
                numeric_median=None if suppressed else column_data.get("numeric_median"),
                sensitivity=classification,
                treatment=treatment,
                profiling_flags=list(column_data.get("profiling_flags", [])),
            )
            db.add(column)
            db.flush()
            columns_by_key[key] = column
            db.add(
                ColumnProfile(
                    dataset_column_id=column.id,
                    excel_errors=column_data.get("excel_errors", {}),
                    sensitivity_suggestions=suggestions,
                    sample_count=min(500, int(column_data.get("total_records", 0))),
                    suppressed=suppressed,
                )
            )
            db.add(
                DatasetColumnTreatment(
                    dataset_column_id=column.id,
                    classification=classification,
                    treatment=treatment,
                    configuration={},
                    rationale="",
                    decided_by=actor.user.id,
                )
            )
            if payload.mapping_template_id:
                db.add(
                    DatasetColumnMapping(
                        dataset_column_id=column.id,
                        template_id=payload.mapping_template_id,
                        template_version=version.mapping_template_version,
                        canonical_field=payload.mappings.get(key),
                        status="confirmed" if payload.mappings.get(key) else "unmapped",
                        match_score=None,
                        user_confirmed=bool(payload.mappings.get(key)),
                    )
                )
        for error_item in sheet_data.get("excel_error_cells", []):
            if len(findings) >= 500:
                break
            findings.append(
                {
                    "worksheet_index": sheet_index,
                    "row": error_item.get("row"),
                    "column": error_item.get("column"),
                    "finding_code": "EXCEL_CELL_ERROR",
                    "severity": "warning",
                    "error": error_item.get("error"),
                }
            )
    dataset.sensitivity = overall_sensitivity
    dataset.record_count = int(profile.get("record_count", 0))
    dataset.worksheet_count = len(selected)
    dataset.column_count = len(columns_by_key)
    dataset.quality_status = str(profile.get("structural_status", "not_assessed"))
    db.add(
        DatasetProfile(
            dataset_version_id=version.id,
            record_count=int(profile.get("record_count", 0)),
            worksheet_count=len(selected),
            column_count=len(columns_by_key),
            structural_status=dataset.quality_status,
            findings=[
                {
                    "code": item["finding_code"],
                    "severity": item["severity"],
                    "worksheet_index": item["worksheet_index"],
                    "row": item["row"],
                    "column": item["column"],
                    "error": item["error"],
                }
                for item in findings[:100]
            ],
        )
    )
    for item in findings:
        worksheet = sheets_by_index.get(item["worksheet_index"])
        db.add(
            IngestionFinding(
                upload_session_id=session.id,
                dataset_version_id=version.id,
                worksheet_id=worksheet.id if worksheet else None,
                cell_reference=None,
                finding_code=item["finding_code"],
                severity=item["severity"],
                message="The workbook contains an Excel error cell.",
                details={"row": item["row"], "column": item["column"], "error": item["error"]},
            )
        )
    db.add(
        IngestionJob(
            upload_session_id=session.id,
            status="completed",
            stage="submitted",
            progress_percent=100,
            completed_at=datetime.now(UTC),
        )
    )
    db.add(
        DatasetLineageNode(
            dataset_version_id=version.id,
            node_type="source_file",
            label=file_record.original_filename[:240],
            details={
                "sha256": file_record.sha256,
                "file_format": file_record.file_format,
                "file_size": file_record.file_size,
                "data_origin": "SYNTHETIC" if synthetic_test_mode else "UNCLASSIFIED",
                "synthetic_development_test": synthetic_test_mode,
            },
        )
    )
    if draft.get("evidence") and not synthetic_test_mode:
        evidence = draft["evidence"]
        db.add(
            AuthorisationAttachment(
                authorisation_id=authorisation.id,
                uploader_id=actor.user.id,
                original_filename=str(evidence["filename"])[:255],
                file_size=int(evidence["file_size"]),
                sha256=str(evidence["sha256"]),
                storage_key=str(evidence["storage_key"]),
                scan_status="passed",
            )
        )
    session.status = "submitted"
    session.current_step = 5
    _notify(
        db,
        owner.id,
        "Synthetic test review requested"
        if synthetic_test_mode
        else "Dataset authorisation requested",
        f"A dataset submission requires your review. Reference: {authorisation_reference}.",
        "/catalogue/authorisations",
    )
    record_event(
        db,
        request,
        "dataset.version.created",
        "success",
        actor_user_id=actor.user.id,
        details={
            "dataset_id": str(dataset.id),
            "version_id": str(version.id),
            "version_number": version.version_number,
            "authorisation_id": str(authorisation.id),
            "data_origin": "SYNTHETIC" if synthetic_test_mode else "UNCLASSIFIED",
            "synthetic_development_test": synthetic_test_mode,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _error(
            409,
            "SUBMISSION_CONFLICT",
            "This upload has already been submitted or conflicts with an existing version.",
        ) from exc
    return {
        "dataset_id": dataset.id,
        "version_id": version.id,
        "version_number": version.version_number,
        "authorisation_id": authorisation.id,
        "authorisation_status": authorisation.status,
        "publication_status": version.publication_status,
        "synthetic_development_test": synthetic_test_mode,
        "idempotent": False,
    }


@router.get("/authorisations")
def list_authorisations(
    actor: OnboardedActor,
    db: DbSession,
    status: str | None = Query(default="pending", max_length=32),
) -> list[dict[str, object]]:
    if (
        "datasets:authorize" not in actor.permissions
        and "datasets:authorization_queue:read" not in actor.permissions
    ):
        raise _error(403, "PERMISSION_DENIED", "You do not have access to the authorisation queue.")
    statement = (
        select(DatasetAuthorisation).order_by(DatasetAuthorisation.submitted_at.desc()).limit(250)
    )
    if status == "all":
        pass
    elif status == "expiring_30d":
        today = date.today()
        statement = statement.where(
            DatasetAuthorisation.status.in_(("approved", "approved_with_conditions")),
            DatasetAuthorisation.valid_until >= today,
            DatasetAuthorisation.valid_until <= today + timedelta(days=30),
        )
    elif status in {
        None,
        "pending",
        "approved",
        "approved_with_conditions",
        "changes_requested",
        "rejected",
        "expired",
        "revoked",
    }:
        if status:
            statement = statement.where(DatasetAuthorisation.status == status)
        else:
            statement = statement.where(DatasetAuthorisation.status == "pending")
    else:
        raise _error(422, "QUEUE_FILTER_INVALID", "Choose a supported authorisation status.")
    if "datasets:authorize" in actor.permissions and not any(
        role.name == "Administrator" for role in actor.roles
    ):
        assigned_ids = select(DataOwnerAssignment.dataset_id).where(
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
        statement = statement.where(
            or_(
                DatasetAuthorisation.owner_user_id == actor.user.id,
                DatasetAuthorisation.dataset_id.in_(assigned_ids),
            )
        )
    rows = db.scalars(statement).all()
    datasets = (
        {
            item.id: item
            for item in db.scalars(
                select(Dataset).where(Dataset.id.in_({row.dataset_id for row in rows}))
            ).all()
        }
        if rows
        else {}
    )
    people = (
        {
            item.id: item
            for item in db.scalars(
                select(User).where(
                    User.id.in_(
                        {
                            user_id
                            for row in rows
                            for user_id in (row.owner_user_id, row.requester_id)
                        }
                    )
                )
            ).all()
        }
        if rows
        else {}
    )
    return [
        {
            "id": item.id,
            "dataset_id": item.dataset_id,
            "dataset_name": datasets[item.dataset_id].name
            if item.dataset_id in datasets
            else "Dataset",
            "requester": people[item.requester_id].display_name
            if item.requester_id in people
            else "Uploader",
            "owner": people[item.owner_user_id].display_name
            if item.owner_user_id in people
            else "Data Owner",
            "purpose_id": item.purpose_id,
            "lawful_basis": item.lawful_basis,
            "reference": item.reference,
            "student_access": item.student_access,
            "conditions": item.conditions,
            "valid_from": item.valid_from,
            "valid_until": item.valid_until,
            "status": item.status,
            "comments": item.comments,
            "submitted_at": item.submitted_at,
            "dataset_sensitivity": datasets[item.dataset_id].sensitivity
            if item.dataset_id in datasets
            else "unclassified",
            "record_count": datasets[item.dataset_id].record_count
            if item.dataset_id in datasets
            else 0,
            "waiting_days": max(0, (date.today() - item.submitted_at.date()).days),
            "evidence": _evidence_summary(db, item.id),
            "can_decide": "datasets:authorize" in actor.permissions
            and item.status == "pending"
            and (
                item.owner_user_id == actor.user.id
                or db.scalar(
                    select(DataOwnerAssignment.id).where(
                        DataOwnerAssignment.dataset_id == item.dataset_id,
                        DataOwnerAssignment.user_id == actor.user.id,
                        DataOwnerAssignment.active.is_(True),
                    )
                )
                is not None
            ),
        }
        for item in rows
    ]


def _evidence_summary(db: Session, authorisation_id: UUID) -> dict[str, object] | None:
    attachment = db.scalar(
        select(AuthorisationAttachment)
        .where(AuthorisationAttachment.authorisation_id == authorisation_id)
        .order_by(AuthorisationAttachment.created_at.desc())
        .limit(1)
    )
    if not attachment:
        return None
    return {
        "filename": attachment.original_filename,
        "file_size": attachment.file_size,
        "scan_status": attachment.scan_status,
        "sha256": attachment.sha256,
    }


@router.get("/authorisations/{authorisation_id}/evidence")
def download_authorisation_evidence(
    authorisation_id: UUID, actor: OnboardedActor, db: DbSession
) -> StreamingResponse:
    if (
        "datasets:authorization_queue:read" not in actor.permissions
        and "datasets:authorize" not in actor.permissions
    ):
        raise _error(404, "EVIDENCE_NOT_FOUND", "The evidence attachment could not be found.")
    row = db.get(DatasetAuthorisation, authorisation_id)
    attachment = db.scalar(
        select(AuthorisationAttachment)
        .where(AuthorisationAttachment.authorisation_id == authorisation_id)
        .order_by(AuthorisationAttachment.created_at.desc())
        .limit(1)
    )
    if not row or not attachment or attachment.scan_status != "passed":
        raise _error(404, "EVIDENCE_NOT_FOUND", "The evidence attachment could not be found.")
    assigned = db.scalar(
        select(DataOwnerAssignment.id).where(
            DataOwnerAssignment.dataset_id == row.dataset_id,
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
    )
    is_administrator = any(role.name == "Administrator" for role in actor.roles)
    if row.owner_user_id != actor.user.id and not assigned and not is_administrator:
        raise _error(404, "EVIDENCE_NOT_FOUND", "The evidence attachment could not be found.")

    def stream():
        with get_storage_service().open(attachment.storage_key) as source:
            while chunk := source.read(64 * 1024):
                yield chunk

    return StreamingResponse(
        stream(),
        media_type="application/pdf",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="authorisation-evidence.pdf"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/authorisations/{authorisation_id}/decision")
def decide_authorisation(
    authorisation_id: UUID,
    payload: AuthorisationDecisionInput,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:authorize")
    row = db.scalar(
        select(DatasetAuthorisation)
        .where(DatasetAuthorisation.id == authorisation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not row:
        raise _error(
            404, "AUTHORISATION_NOT_FOUND", "The authorisation request could not be found."
        )
    assigned = db.scalar(
        select(DataOwnerAssignment.id).where(
            DataOwnerAssignment.dataset_id == row.dataset_id,
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
    )
    if row.owner_user_id != actor.user.id and not assigned:
        raise _error(
            403, "OWNER_DECISION_DENIED", "Only the assigned Data Owner may decide this request."
        )
    if row.status != "pending":
        raise _error(
            409,
            "AUTHORISATION_ALREADY_DECIDED",
            "This authorisation request has already been decided.",
        )
    if payload.decision == "approved_with_conditions" and not payload.conditions.strip():
        raise _error(422, "CONDITIONS_REQUIRED", "Add the conditions that apply to this approval.")
    now = datetime.now(UTC)
    if (
        payload.decision in {"approved", "approved_with_conditions"}
        and row.valid_until < now.date()
    ):
        raise _error(
            409,
            "AUTHORISATION_EXPIRED",
            "An expired authorisation cannot be approved. Ask the uploader to submit current "
            "evidence.",
        )
    row.status = payload.decision
    row.comments = payload.comments.strip()
    row.decided_at = now
    dataset = db.get(Dataset, row.dataset_id)
    dataset.authorisation_status = payload.decision
    if payload.decision in {"approved", "approved_with_conditions"}:
        if payload.conditions.strip():
            row.conditions = payload.conditions.strip()
        grant_exists = db.scalar(
            select(DatasetAccessGrant.id).where(
                DatasetAccessGrant.dataset_id == dataset.id,
                DatasetAccessGrant.user_id == row.requester_id,
                DatasetAccessGrant.purpose_id == row.purpose_id,
                DatasetAccessGrant.revoked_at.is_(None),
                DatasetAccessGrant.valid_from <= now.date(),
                DatasetAccessGrant.valid_until >= now.date(),
            )
        )
        if not grant_exists:
            db.add(
                DatasetAccessGrant(
                    dataset_id=dataset.id,
                    user_id=row.requester_id,
                    purpose_id=row.purpose_id,
                    student_access=row.student_access,
                    conditions=row.conditions,
                    valid_from=row.valid_from,
                    valid_until=row.valid_until,
                    granted_by=actor.user.id,
                )
            )
    else:
        dataset.authorisation_status = payload.decision
    db.add(
        AuthorisationDecision(
            authorisation_id=row.id,
            decided_by=actor.user.id,
            decision=payload.decision,
            comments=payload.comments.strip(),
        )
    )
    requester_title = (
        "Dataset authorisation approved"
        if payload.decision.startswith("approved")
        else "Dataset authorisation updated"
    )
    _notify(
        db,
        row.requester_id,
        requester_title,
        (
            f"The Data Owner recorded: {payload.decision.replace('_', ' ')}. "
            "Review the comments and next steps."
        ),
        f"/catalogue/{dataset.id}",
    )
    record_event(
        db,
        request,
        "dataset.authorisation.decided",
        "success",
        actor_user_id=actor.user.id,
        target_user_id=row.requester_id,
        details={
            "dataset_id": str(dataset.id),
            "authorisation_id": str(row.id),
            "decision": payload.decision,
        },
    )
    db.commit()
    return {"id": row.id, "status": row.status, "decided_at": row.decided_at}


@router.post("/datasets/{dataset_id}/archive")
def archive_dataset(
    dataset_id: UUID,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:archive")
    dataset = _dataset_or_404(db, dataset_id)
    assignment = db.scalar(
        select(DataOwnerAssignment.id).where(
            DataOwnerAssignment.dataset_id == dataset.id,
            DataOwnerAssignment.user_id == actor.user.id,
            DataOwnerAssignment.active.is_(True),
        )
    )
    if dataset.owner_user_id != actor.user.id and not assignment:
        raise _error(
            403, "OWNER_ARCHIVE_DENIED", "Only the assigned Data Owner may archive this dataset."
        )
    if dataset.archived_at:
        return {"id": dataset.id, "archived_at": dataset.archived_at, "idempotent": True}
    dataset.archived_at = datetime.now(UTC)
    dataset.lifecycle_status = "archived"
    db.query(DatasetAccessGrant).filter(
        DatasetAccessGrant.dataset_id == dataset.id, DatasetAccessGrant.revoked_at.is_(None)
    ).update({DatasetAccessGrant.revoked_at: dataset.archived_at}, synchronize_session=False)
    record_event(
        db,
        request,
        "dataset.archived",
        "success",
        actor_user_id=actor.user.id,
        details={"dataset_id": str(dataset.id)},
    )
    db.commit()
    return {"id": dataset.id, "archived_at": dataset.archived_at, "idempotent": False}


@router.get("/collections")
def list_collections(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    _require(actor, "datasets:view_approved")
    rows = db.scalars(
        select(DatasetCollection)
        .where(DatasetCollection.owner_user_id == actor.user.id)
        .order_by(DatasetCollection.name)
    ).all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "dataset_count": int(
                db.scalar(
                    select(func.count(DatasetCollectionItem.id)).where(
                        DatasetCollectionItem.collection_id == item.id
                    )
                )
                or 0
            ),
            "created_at": item.created_at,
        }
        for item in rows
    ]


@router.get("/collections/{collection_id}")
def get_collection(collection_id: UUID, actor: OnboardedActor, db: DbSession) -> dict[str, object]:
    _require(actor, "datasets:view_approved")
    collection = db.scalar(
        select(DatasetCollection).where(
            DatasetCollection.id == collection_id,
            DatasetCollection.owner_user_id == actor.user.id,
        )
    )
    if not collection:
        raise _error(404, "COLLECTION_NOT_FOUND", "The collection could not be found.")
    datasets = db.scalars(
        select(Dataset)
        .join(DatasetCollectionItem, DatasetCollectionItem.dataset_id == Dataset.id)
        .where(DatasetCollectionItem.collection_id == collection.id)
        .order_by(Dataset.name)
    ).all()
    return {
        "id": collection.id,
        "name": collection.name,
        "description": collection.description,
        "datasets": [
            _dataset_summary(
                dataset,
                db.get(DatasetCategory, dataset.category_id),
                db.get(User, dataset.owner_user_id),
            )
            for dataset in datasets
            if _permission_to_view_dataset(actor, dataset, db)
        ],
    }


@router.post("/collections", status_code=201)
def create_collection(
    payload: CollectionCreate, actor: Annotated[Actor, Depends(onboarded_csrf_actor)], db: DbSession
) -> dict[str, object]:
    _require(actor, "datasets:view_approved")
    item = DatasetCollection(
        owner_user_id=actor.user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _error(
            409, "COLLECTION_NAME_EXISTS", "A collection with this name already exists."
        ) from exc
    return {"id": item.id, "name": item.name, "description": item.description, "dataset_count": 0}


@router.put("/collections/{collection_id}/datasets")
def add_collection_dataset(
    collection_id: UUID,
    payload: CollectionItemInput,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    _require(actor, "datasets:view_approved")
    collection = db.scalar(
        select(DatasetCollection).where(
            DatasetCollection.id == collection_id, DatasetCollection.owner_user_id == actor.user.id
        )
    )
    dataset = _dataset_or_404(db, payload.dataset_id)
    if not collection or not _permission_to_view_dataset(actor, dataset, db):
        raise _error(
            404, "COLLECTION_OR_DATASET_NOT_FOUND", "The collection or dataset could not be found."
        )
    exists = db.scalar(
        select(DatasetCollectionItem.id).where(
            DatasetCollectionItem.collection_id == collection.id,
            DatasetCollectionItem.dataset_id == dataset.id,
        )
    )
    if not exists:
        db.add(DatasetCollectionItem(collection_id=collection.id, dataset_id=dataset.id))
        db.commit()
    return {"collection_id": collection.id, "dataset_id": dataset.id, "added": True}


@router.delete("/collections/{collection_id}/datasets/{dataset_id}", status_code=204)
def remove_collection_dataset(
    collection_id: UUID,
    dataset_id: UUID,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> Response:
    _require(actor, "datasets:view_approved")
    collection = db.scalar(
        select(DatasetCollection).where(
            DatasetCollection.id == collection_id, DatasetCollection.owner_user_id == actor.user.id
        )
    )
    if not collection:
        raise _error(404, "COLLECTION_NOT_FOUND", "The collection could not be found.")
    db.query(DatasetCollectionItem).filter(
        DatasetCollectionItem.collection_id == collection.id,
        DatasetCollectionItem.dataset_id == dataset_id,
    ).delete(synchronize_session=False)
    db.commit()
    return Response(status_code=204)
