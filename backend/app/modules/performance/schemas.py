"""Typed requests for APP performance processing routes."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ValidationRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    narrative_dataset_version_id: UUID | None = None
    reference_dataset_version_id: UUID | None = None
    rule_set_id: UUID | None = None
    dry_run: bool = False


class ValidationRuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(pattern=r"^R-0[1-8]$")
    name: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=4000)
    enabled: bool
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    dimension: Literal["validity", "consistency", "uniqueness", "completeness", "timeliness"]
    tolerance: str = Field(pattern=r"^\d+(?:\.\d{1,10})?$")
    publication_blocking: bool

    @field_validator("name", "description")
    @classmethod
    def text_is_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value

    @field_validator("tolerance")
    @classmethod
    def tolerance_is_bounded(cls, value: str) -> str:
        from decimal import Decimal

        if Decimal(value) > Decimal("1000000000000000000"):
            raise ValueError("tolerance is too large")
        return value


class ValidationRuleSetVersionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=4000)
    rules: list[ValidationRuleInput] = Field(min_length=8, max_length=8)

    @field_validator("name", "description")
    @classmethod
    def text_is_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value

    @model_validator(mode="after")
    def complete_rule_catalogue(self) -> "ValidationRuleSetVersionInput":
        expected = {f"R-{number:02}" for number in range(1, 9)}
        actual = {rule.rule_id for rule in self.rules}
        if actual != expected:
            raise ValueError("A version must contain each supported APP rule exactly once")
        if not any(rule.enabled for rule in self.rules):
            raise ValueError("At least one APP validation rule must remain enabled")
        for rule_id in ("R-01", "R-02"):
            rule = next(item for item in self.rules if item.rule_id == rule_id)
            if not rule.enabled or rule.severity != "CRITICAL" or not rule.publication_blocking:
                raise ValueError(
                    f"{rule_id} must remain enabled, critical and publication-blocking"
                )
        return self


class ReconciliationDecisionFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["all", "matched", "unreconciled"] = "all"


class FindingCommentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str = Field(min_length=1, max_length=4000)


class FindingAssignmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_to: UUID | None


class FindingResolutionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["correction_requested", "resolved"]
    rationale: str = Field(min_length=1, max_length=4000)


class ExceptionRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rationale: str = Field(min_length=10, max_length=4000)


class ExceptionDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "rejected"]
    rationale: str = Field(min_length=10, max_length=4000)


class ReconciliationDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal[
        "accept_source_a",
        "accept_source_b",
        "request_correction",
        "owner_to_confirm",
        "keep_both",
        "defer",
    ]
    rationale: str = Field(min_length=10, max_length=4000)


class ReconciliationCommentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str = Field(min_length=1, max_length=4000)
