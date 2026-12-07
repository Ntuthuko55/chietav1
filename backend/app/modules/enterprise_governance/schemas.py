"""Validated API contracts for enterprise governance."""

from datetime import datetime
from math import isfinite
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    source_type: str = Field(
        pattern="^(file_upload|internal_api|external_api|database|document_store|other)$"
    )
    description: str = Field(default="", max_length=4000)
    owner: str = Field(default="", max_length=160)
    integration_method: str = Field(
        default="manual_upload", pattern="^(manual_upload|api|database|document_storage|other)$"
    )
    secret_reference: str | None = Field(
        default=None,
        max_length=240,
        pattern=r"^(vault|secret|env):[/A-Za-z0-9_.-]+$",
    )
    is_synthetic: bool = False


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    source_type: str
    description: str
    owner: str
    integration_method: str
    enabled: bool
    connection_status: str = "not_configured"
    secret_reference_configured: bool = False
    is_synthetic: bool
    created_at: datetime


class DictionaryEntryCreate(BaseModel):
    dataset_id: UUID | None = None
    field_name: str = Field(min_length=1, max_length=160)
    display_name: str = Field(min_length=1, max_length=160)
    data_type: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=4000)
    business_definition: str = Field(default="", max_length=4000)
    validation_rules: list[dict[str, object]] = Field(default_factory=list, max_length=30)
    mandatory: bool = False
    sensitivity: str = Field(
        default="UNCLASSIFIED", pattern="^(UNCLASSIFIED|PUBLIC|INTERNAL|CONFIDENTIAL|RESTRICTED)$"
    )
    owner: str = Field(default="", max_length=160)


class DictionaryEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    dataset_id: UUID | None
    field_name: str
    display_name: str
    data_type: str
    description: str
    business_definition: str
    validation_rules: list[dict[str, object]]
    mandatory: bool
    sensitivity: str
    owner: str
    updated_at: datetime


class DictionaryEntryUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    data_type: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=4000)
    business_definition: str | None = Field(default=None, max_length=4000)
    validation_rules: list[dict[str, object]] | None = Field(default=None, max_length=30)
    mandatory: bool | None = None
    sensitivity: str | None = Field(
        default=None, pattern="^(UNCLASSIFIED|PUBLIC|INTERNAL|CONFIDENTIAL|RESTRICTED)$"
    )
    owner: str | None = Field(default=None, max_length=160)


class QualityRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    dimension: str = Field(
        pattern="^(completeness|accuracy|consistency|validity|uniqueness|timeliness|referential_integrity)$"
    )
    dataset_id: UUID | None = None
    field_name: str | None = Field(default=None, max_length=160)
    rule_type: str = Field(
        pattern=(
            "^(not_null|numeric_range|unique|max_missing_percent|minimum_distinct_count|"
            "no_excel_errors)$"
        )
    )
    configuration: dict[str, object] = Field(default_factory=dict, max_length=30)

    @model_validator(mode="after")
    def validate_configuration(self) -> "QualityRuleCreate":
        compatible_dimensions = {
            "not_null": {"completeness"},
            "numeric_range": {"validity"},
            "unique": {"uniqueness"},
            "max_missing_percent": {"completeness"},
            "minimum_distinct_count": {"uniqueness"},
            "no_excel_errors": {"validity"},
        }
        if self.dimension not in compatible_dimensions[self.rule_type]:
            raise ValueError("The selected rule type is incompatible with its quality dimension.")
        if self.rule_type == "numeric_range":
            bounds = {"minimum", "maximum"}.intersection(self.configuration)
            if not bounds:
                raise ValueError("A numeric range rule needs a minimum or maximum value.")
            values = [self.configuration[key] for key in bounds]
            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                for value in values
            ):
                raise ValueError("Numeric range bounds must be finite numbers.")
            if (
                "minimum" in self.configuration
                and "maximum" in self.configuration
                and self.configuration["minimum"] > self.configuration["maximum"]
            ):
                raise ValueError("Minimum must be less than or equal to maximum.")
        if self.rule_type == "max_missing_percent":
            value = self.configuration.get("maximum_percent")
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                or not 0 <= value <= 100
            ):
                raise ValueError("maximum_percent must be between 0 and 100.")
        if self.rule_type == "minimum_distinct_count":
            value = self.configuration.get("minimum")
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("minimum must be a non-negative integer.")
        if self.rule_type == "no_excel_errors" and self.configuration:
            raise ValueError("no_excel_errors does not accept configuration.")
        return self


class QualityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    dimension: str
    dataset_id: UUID | None
    field_name: str | None
    rule_type: str
    configuration: dict[str, object]
    enabled: bool
    created_at: datetime


class JobDefinitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str
    description: str
    enabled: bool
    schedule_expression: str | None
    interval_seconds: int | None
    next_run_at: datetime | None
    max_attempts: int
    dataset_id: UUID | None
    handler_key: str
    runner_status: str = "not_configured"
    is_synthetic: bool
    created_at: datetime


class JobRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    job_id: UUID
    status: str
    message: str
    attempt: int
    started_at: datetime | None
    completed_at: datetime | None
    requested_by: UUID | None
    dataset_id: UUID | None
    result: dict[str, object]
    is_synthetic: bool
    created_at: datetime


class QualityRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    dataset_id: UUID
    dataset_version_id: UUID
    triggered_by: UUID | None
    status: str
    rules_evaluated: int
    issues_found: int
    summary: dict[str, object]
    started_at: datetime
    completed_at: datetime | None


class DictionaryHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    entry_id: UUID
    action: str
    snapshot: dict[str, object]
    actor_user_id: UUID | None
    created_at: datetime


class IntegrationExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_id: UUID
    operation: str
    status: str
    message: str
    actor_user_id: UUID | None
    attempted_at: datetime


class JobDefinitionCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern="^[a-z0-9][a-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=4000)
    dataset_id: UUID
    interval_seconds: int | None = Field(default=None, ge=60, le=31_536_000)
    max_attempts: int = Field(default=3, ge=1, le=5)
    is_synthetic: bool = False


class QualityIssueUpdate(BaseModel):
    kind: str = Field(default="quality_rule", pattern="^(quality_rule|ingestion)$")
    assigned_to: UUID | None = None
    resolution_comment: str = Field(min_length=2, max_length=4000)
    status: str = Field(pattern="^(open|resolved)$")


class SourceUpdate(BaseModel):
    owner: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    enabled: bool | None = None
