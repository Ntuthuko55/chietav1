"""Governed dataset metadata, upload state and immutable ingestion evidence."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class DatasetCategory(Base):
    __tablename__ = "dataset_categories"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(48), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DataPurpose(Base):
    __tablename__ = "data_purposes"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        CheckConstraint(
            "sensitivity IN ('unclassified', 'public', 'internal', 'restricted', "
            "'highly_restricted')",
            name="sensitivity",
        ),
        Index("ix_datasets_category_status", "category_id", "lifecycle_status"),
        Index("ix_datasets_owner_status", "owner_user_id", "lifecycle_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(240), index=True)
    description: Mapped[str] = mapped_column(Text)
    category_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_categories.id", ondelete="RESTRICT")
    )
    owner_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    steward_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    source_organisation: Mapped[str] = mapped_column(String(200))
    source_description: Mapped[str] = mapped_column(Text)
    source_reference: Mapped[str | None] = mapped_column(String(300))
    permitted_purpose_id: Mapped[UUID] = mapped_column(
        ForeignKey("data_purposes.id", ondelete="RESTRICT")
    )
    lawful_basis: Mapped[str] = mapped_column(String(32))
    sensitivity: Mapped[str] = mapped_column(
        String(32), default="unclassified", server_default="unclassified"
    )
    financial_year_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("financial_years.id", ondelete="RESTRICT")
    )
    reporting_period_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("reporting_periods.id", ondelete="RESTRICT")
    )
    extract_date: Mapped[date | None] = mapped_column(Date)
    record_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    worksheet_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    column_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    lifecycle_status: Mapped[str] = mapped_column(
        String(24), default="active", server_default="active"
    )
    authorisation_status: Mapped[str] = mapped_column(
        String(32), default="pending", server_default="pending"
    )
    quality_status: Mapped[str] = mapped_column(
        String(32), default="not_assessed", server_default="not_assessed"
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "version_number", name="uq_dataset_versions_dataset_version"
        ),
        UniqueConstraint("dataset_id", "idempotency_key", name="uq_dataset_versions_idempotency"),
        Index("ix_dataset_versions_dataset_created", "dataset_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    version_number: Mapped[int] = mapped_column(Integer)
    previous_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT")
    )
    financial_year_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("financial_years.id", ondelete="RESTRICT")
    )
    reporting_period_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("reporting_periods.id", ondelete="RESTRICT")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    file_size: Mapped[int] = mapped_column(BigInteger)
    file_format: Mapped[str] = mapped_column(String(16))
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(700))
    uploader_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    extract_date: Mapped[date | None] = mapped_column(Date)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    worksheet_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    record_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    mapping_template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("mapping_templates.id", ondelete="SET NULL")
    )
    mapping_template_version: Mapped[int | None] = mapped_column(Integer)
    authorisation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_authorisations.id", ondelete="SET NULL")
    )
    validation_status: Mapped[str] = mapped_column(
        String(32), default="not_assessed", server_default="not_assessed"
    )
    publication_status: Mapped[str] = mapped_column(
        String(24), default="draft", server_default="draft"
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(24), default="draft", server_default="draft"
    )
    idempotency_key: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UploadSession(Base):
    __tablename__ = "upload_sessions"
    __table_args__ = (
        UniqueConstraint("uploader_id", "idempotency_key", name="uq_upload_sessions_idempotency"),
        Index("ix_upload_sessions_owner_status", "uploader_id", "status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    uploader_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_dataset_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("datasets.id", ondelete="SET NULL")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    file_format: Mapped[str] = mapped_column(String(16))
    content_type: Mapped[str] = mapped_column(String(120))
    total_size: Mapped[int] = mapped_column(BigInteger)
    expected_sha256: Mapped[str | None] = mapped_column(String(64))
    total_chunks: Mapped[int] = mapped_column(Integer)
    chunk_size: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="created", server_default="created")
    current_step: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    draft_data: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(80))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class UploadChunk(Base):
    __tablename__ = "upload_chunks"
    __table_args__ = (
        UniqueConstraint("upload_session_id", "chunk_index", name="uq_upload_chunks_session_index"),
        CheckConstraint("chunk_index >= 0 AND chunk_size > 0", name="chunk_bounds"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="CASCADE")
    )
    chunk_index: Mapped[int] = mapped_column(Integer)
    chunk_size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(700), unique=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class UploadDraft(Base):
    __tablename__ = "upload_drafts"
    __table_args__ = (UniqueConstraint("upload_session_id", name="uq_upload_drafts_session"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="CASCADE")
    )
    owner_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    current_step: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    draft_data: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DatasetFile(Base):
    __tablename__ = "dataset_files"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="RESTRICT"), unique=True
    )
    dataset_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    file_size: Mapped[int] = mapped_column(BigInteger)
    file_format: Mapped[str] = mapped_column(String(16))
    content_type: Mapped[str] = mapped_column(String(120))
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(700), unique=True)
    storage_zone: Mapped[str] = mapped_column(
        String(24), default="quarantine", server_default="quarantine"
    )
    uploaded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetWorksheet(Base):
    __tablename__ = "dataset_worksheets"
    __table_args__ = (
        UniqueConstraint("dataset_file_id", "sheet_index", name="uq_dataset_worksheets_file_index"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_file_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_files.id", ondelete="CASCADE")
    )
    sheet_name: Mapped[str] = mapped_column(String(180))
    sheet_index: Mapped[int] = mapped_column(Integer)
    selected: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    row_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    column_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    header_row: Mapped[int | None] = mapped_column(Integer)
    merged_cell_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    formula_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    processing_status: Mapped[str] = mapped_column(
        String(24), default="discovered", server_default="discovered"
    )


class FileScanResult(Base):
    __tablename__ = "file_scan_results"
    __table_args__ = (Index("ix_file_scan_results_session", "upload_session_id", "scanned_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="CASCADE")
    )
    dataset_file_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_files.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(24))
    scanner_name: Mapped[str] = mapped_column(String(120))
    result: Mapped[str] = mapped_column(String(120))
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetProfile(Base):
    __tablename__ = "dataset_profiles"
    __table_args__ = (UniqueConstraint("dataset_version_id", name="uq_dataset_profiles_version"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE")
    )
    record_count: Mapped[int] = mapped_column(BigInteger)
    worksheet_count: Mapped[int] = mapped_column(Integer)
    column_count: Mapped[int] = mapped_column(Integer)
    structural_status: Mapped[str] = mapped_column(String(32))
    findings: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    profiled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DatasetColumn(Base):
    __tablename__ = "dataset_columns"
    __table_args__ = (
        UniqueConstraint(
            "dataset_version_id", "worksheet_id", "position", name="uq_dataset_columns_position"
        ),
        Index("ix_dataset_columns_version", "dataset_version_id", "worksheet_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE")
    )
    worksheet_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_worksheets.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(Integer)
    original_name: Mapped[str] = mapped_column(String(240))
    canonical_field_name: Mapped[str | None] = mapped_column(String(120))
    inferred_type: Mapped[str] = mapped_column(String(32))
    total_records: Mapped[int] = mapped_column(BigInteger)
    missing_values: Mapped[int] = mapped_column(BigInteger)
    missing_percent: Mapped[float] = mapped_column()
    distinct_count: Mapped[int] = mapped_column(BigInteger)
    duplicate_values: Mapped[int] = mapped_column(BigInteger)
    minimum_value: Mapped[str | None] = mapped_column(String(500))
    maximum_value: Mapped[str | None] = mapped_column(String(500))
    numeric_mean: Mapped[float | None] = mapped_column()
    numeric_median: Mapped[float | None] = mapped_column()
    sensitivity: Mapped[str] = mapped_column(
        String(32), default="unclassified", server_default="unclassified"
    )
    treatment: Mapped[str] = mapped_column(String(24), default="review", server_default="review")
    profiling_flags: Mapped[list[str]] = mapped_column(JSON, default=list)


class ColumnProfile(Base):
    __tablename__ = "column_profiles"
    __table_args__ = (UniqueConstraint("dataset_column_id", name="uq_column_profiles_column"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_column_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_columns.id", ondelete="CASCADE")
    )
    excel_errors: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    category_frequencies: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    histogram: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    sensitivity_suggestions: Mapped[list[str]] = mapped_column(JSON, default=list)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    suppressed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class DataOwnerAssignment(Base):
    __tablename__ = "data_owner_assignments"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "user_id",
            "assignment_type",
            name="uq_data_owner_assignments_dataset_user_type",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assignment_type: Mapped[str] = mapped_column(String(16))
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetAuthorisation(Base):
    __tablename__ = "dataset_authorisations"
    __table_args__ = (
        Index("ix_dataset_authorisations_owner_status", "owner_user_id", "status", "submitted_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    requester_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    owner_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    purpose_id: Mapped[UUID] = mapped_column(ForeignKey("data_purposes.id", ondelete="RESTRICT"))
    lawful_basis: Mapped[str] = mapped_column(String(32))
    reference: Mapped[str] = mapped_column(String(120))
    student_access: Mapped[str] = mapped_column(String(24))
    conditions: Mapped[str] = mapped_column(Text, default="")
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending")
    comments: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthorisationAttachment(Base):
    __tablename__ = "authorisation_attachments"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    authorisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_authorisations.id", ondelete="CASCADE")
    )
    uploader_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    original_filename: Mapped[str] = mapped_column(String(255))
    file_size: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(700), unique=True)
    scan_status: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuthorisationDecision(Base):
    __tablename__ = "authorisation_decisions"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approved', 'approved_with_conditions', 'changes_requested', 'rejected')",
            name="decision",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    authorisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_authorisations.id", ondelete="RESTRICT")
    )
    decided_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decision: Mapped[str] = mapped_column(String(32))
    comments: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MappingTemplate(Base):
    __tablename__ = "mapping_templates"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_mapping_templates_code_version"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(180))
    version: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MappingTemplateField(Base):
    __tablename__ = "mapping_template_fields"
    __table_args__ = (
        UniqueConstraint(
            "template_id", "canonical_field", name="uq_mapping_template_fields_target"
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    template_id: Mapped[UUID] = mapped_column(
        ForeignKey("mapping_templates.id", ondelete="CASCADE")
    )
    canonical_field: Mapped[str] = mapped_column(String(120))
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    expected_type: Mapped[str] = mapped_column(String(32))
    required: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    position: Mapped[int] = mapped_column(Integer)


class DatasetColumnMapping(Base):
    __tablename__ = "dataset_column_mappings"
    __table_args__ = (
        UniqueConstraint("dataset_column_id", name="uq_dataset_column_mappings_column"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_column_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_columns.id", ondelete="CASCADE")
    )
    template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("mapping_templates.id", ondelete="SET NULL")
    )
    template_version: Mapped[int | None] = mapped_column(Integer)
    canonical_field: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24))
    match_score: Mapped[float | None] = mapped_column()
    user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class DatasetColumnTreatment(Base):
    __tablename__ = "dataset_column_treatments"
    __table_args__ = (
        UniqueConstraint("dataset_column_id", name="uq_dataset_column_treatments_column"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_column_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_columns.id", ondelete="CASCADE")
    )
    classification: Mapped[str] = mapped_column(String(32))
    treatment: Mapped[str] = mapped_column(String(24))
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    rationale: Mapped[str] = mapped_column(Text, default="")
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetAccessGrant(Base):
    __tablename__ = "dataset_access_grants"
    __table_args__ = (
        CheckConstraint("(user_id IS NOT NULL) <> (role_id IS NOT NULL)", name="one_subject"),
        Index(
            "ix_dataset_access_grants_dataset_purpose", "dataset_id", "purpose_id", "valid_until"
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[UUID | None] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    purpose_id: Mapped[UUID] = mapped_column(ForeignKey("data_purposes.id", ondelete="RESTRICT"))
    student_access: Mapped[str] = mapped_column(
        String(24), default="no_access", server_default="no_access"
    )
    conditions: Mapped[str] = mapped_column(Text, default="")
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date] = mapped_column(Date)
    granted_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetCollection(Base):
    __tablename__ = "dataset_collections"
    __table_args__ = (
        UniqueConstraint("owner_user_id", "name", name="uq_dataset_collections_owner_name"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetCollectionItem(Base):
    __tablename__ = "dataset_collection_items"
    __table_args__ = (
        UniqueConstraint(
            "collection_id", "dataset_id", name="uq_dataset_collection_items_collection_dataset"
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    collection_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_collections.id", ondelete="CASCADE")
    )
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetLineageNode(Base):
    __tablename__ = "dataset_lineage_nodes"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    dataset_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE")
    )
    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_lineage_nodes.id", ondelete="SET NULL")
    )
    node_type: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(240))
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = (Index("ix_ingestion_jobs_status_updated", "status", "updated_at"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(24))
    stage: Mapped[str] = mapped_column(String(32))
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_code: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IngestionFinding(Base):
    __tablename__ = "ingestion_findings"
    __table_args__ = (
        Index("ix_ingestion_findings_version", "dataset_version_id", "severity"),
        Index("ix_ingestion_findings_status_created", "status", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    upload_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("upload_sessions.id", ondelete="CASCADE")
    )
    dataset_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE")
    )
    worksheet_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_worksheets.id", ondelete="SET NULL")
    )
    column_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dataset_columns.id", ondelete="SET NULL")
    )
    cell_reference: Mapped[str | None] = mapped_column(String(32))
    finding_code: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="open", server_default="open")
    assigned_to: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolution_comment: Mapped[str] = mapped_column(Text, default="", server_default="")
    resolved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
