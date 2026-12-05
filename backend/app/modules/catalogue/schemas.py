"""Validated request bodies for the catalogue and controlled upload API."""

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CatalogueModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UploadCreate(CatalogueModel):
    filename: str = Field(min_length=1, max_length=255)
    file_size: int = Field(gt=0)
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")
    dataset_id: UUID | None = None


class WorksheetSelection(CatalogueModel):
    selected_sheet_indexes: list[int] = Field(min_length=1, max_length=200)
    header_rows: dict[int, int] = Field(default_factory=dict)


class CategoryCreate(CatalogueModel):
    code: str = Field(min_length=2, max_length=48, pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)


class MappingTemplateFieldCreate(CatalogueModel):
    canonical_field: str = Field(min_length=1, max_length=96, pattern=r"^[a-z][a-z0-9_]*$")
    aliases: list[str] = Field(default_factory=list, max_length=30)
    expected_type: Literal[
        "text",
        "identifier",
        "decimal",
        "integer",
        "percentage",
        "date",
        "datetime",
        "category",
        "boolean",
    ] = "text"
    required: bool = False
    position: int = Field(ge=1, le=500)

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, value: list[str]) -> list[str]:
        aliases = [alias.strip() for alias in value]
        if any(not alias or len(alias) > 240 for alias in aliases):
            raise ValueError("Mapping aliases must contain 1 to 240 characters.")
        return list(dict.fromkeys(aliases))


class MappingTemplateCreate(CatalogueModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    category: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=3, max_length=180)
    fields: list[MappingTemplateFieldCreate] = Field(min_length=1, max_length=250)


class MappingTemplateVersionCreate(CatalogueModel):
    category: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=3, max_length=180)
    fields: list[MappingTemplateFieldCreate] = Field(min_length=1, max_length=250)


class UploadDraftUpdate(CatalogueModel):
    current_step: int = Field(ge=1, le=5)
    draft_data: dict[str, Any] = Field(default_factory=dict)


class UploadSubmission(CatalogueModel):
    name: str = Field(min_length=3, max_length=240)
    description: str = Field(min_length=10, max_length=5000)
    category_id: UUID
    owner_user_id: UUID
    steward_user_id: UUID | None = None
    source_organisation: str = Field(min_length=2, max_length=200)
    source_description: str = Field(min_length=10, max_length=5000)
    source_reference: str | None = Field(default=None, max_length=300)
    purpose_id: UUID
    lawful_basis: str = Field(min_length=3, max_length=32)
    financial_year_id: UUID
    reporting_period_id: UUID
    extract_date: date | None = None
    mapping_template_id: UUID | None = None
    mappings: dict[str, str | None] = Field(default_factory=dict)
    classifications: dict[str, str] = Field(default_factory=dict)
    treatments: dict[str, str] = Field(default_factory=dict)
    reference: str = Field(min_length=2, max_length=120)
    student_access: str = Field(default="no_access", max_length=24)
    conditions: str = Field(default="", max_length=5000)
    valid_from: date
    valid_until: date
    uploader_declaration: bool


class AuthorisationDecisionInput(CatalogueModel):
    decision: str = Field(
        pattern=r"^(approved|approved_with_conditions|changes_requested|rejected)$"
    )
    comments: str = Field(min_length=5, max_length=5000)
    conditions: str = Field(default="", max_length=5000)


class CollectionCreate(CatalogueModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)


class CollectionItemInput(CatalogueModel):
    dataset_id: UUID
