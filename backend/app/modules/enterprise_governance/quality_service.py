"""Evaluate governed rules against persisted, privacy-safe catalogue profiles."""

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalogue.models import ColumnProfile, Dataset, DatasetColumn, DatasetVersion
from app.modules.enterprise_governance.models import (
    GovernanceQualityIssue,
    GovernanceQualityRule,
    GovernanceQualityRun,
)


def _number(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        return None


def _matches_field(column: DatasetColumn, field_name: str | None) -> bool:
    if not field_name:
        return True
    target = field_name.strip().casefold()
    return target in {
        column.original_name.strip().casefold(),
        (column.canonical_field_name or "").strip().casefold(),
    }


def _evaluate(
    rule: GovernanceQualityRule,
    column: DatasetColumn,
    profile: ColumnProfile | None = None,
) -> tuple[str | None, int | None]:
    if rule.rule_type == "not_null" and column.missing_values:
        return "MISSING_VALUES", int(column.missing_values)
    if rule.rule_type == "unique" and column.duplicate_values:
        return "DUPLICATE_VALUES", int(column.duplicate_values)
    if rule.rule_type == "numeric_range":
        minimum = _number(column.minimum_value)
        maximum = _number(column.maximum_value)
        configured_minimum = _number(str(rule.configuration.get("minimum")))
        configured_maximum = _number(str(rule.configuration.get("maximum")))
        if (
            minimum is not None and configured_minimum is not None and minimum < configured_minimum
        ) or (
            maximum is not None and configured_maximum is not None and maximum > configured_maximum
        ):
            # Profile extrema prove a violation, but not how many rows violate it.
            return "NUMERIC_RANGE_EXCEEDED", None
        if (configured_minimum is not None and minimum is None) or (
            configured_maximum is not None and maximum is None
        ):
            return "PROFILE_SUMMARY_UNAVAILABLE", None
    if rule.rule_type == "max_missing_percent":
        maximum = float(rule.configuration["maximum_percent"])
        if float(column.missing_percent) > maximum:
            return "MISSING_PERCENT_EXCEEDED", int(column.missing_values)
    if rule.rule_type == "minimum_distinct_count":
        minimum = int(rule.configuration["minimum"])
        if int(column.distinct_count) < minimum:
            return "DISTINCT_COUNT_BELOW_MINIMUM", None
    if rule.rule_type == "no_excel_errors":
        if profile is None:
            return "PROFILE_SUMMARY_UNAVAILABLE", None
        error_count = sum(int(count) for count in profile.excel_errors.values())
        if error_count:
            return "EXCEL_ERRORS_FOUND", error_count
    if rule.rule_type == "allowed_values":
        return "EXECUTOR_UNSUPPORTED", None
    return None, 0


def run_dataset_quality(
    db: Session, dataset_id: UUID, actor_id: UUID | None
) -> GovernanceQualityRun:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise LookupError("Dataset not found")
    version = db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.created_at.desc())
        .limit(1)
    )
    if version is None:
        raise ValueError("Dataset has no stored version to validate")

    run = GovernanceQualityRun(
        dataset_id=dataset_id,
        dataset_version_id=version.id,
        triggered_by=actor_id,
        status="running",
    )
    db.add(run)
    db.flush()

    rules = db.scalars(
        select(GovernanceQualityRule).where(
            GovernanceQualityRule.enabled.is_(True),
            (GovernanceQualityRule.dataset_id.is_(None))
            | (GovernanceQualityRule.dataset_id == dataset_id),
        )
    ).all()
    columns = db.scalars(
        select(DatasetColumn)
        .where(DatasetColumn.dataset_version_id == version.id)
        .order_by(DatasetColumn.position)
    ).all()
    if not columns:
        raise ValueError(
            "No stored catalogue column profile is available for this dataset version."
        )

    evaluated = 0
    unsupported = 0
    issue_count = 0
    profiles = {
        profile.dataset_column_id: profile
        for profile in db.scalars(
            select(ColumnProfile).where(
                ColumnProfile.dataset_column_id.in_([column.id for column in columns])
            )
        ).all()
    }
    for rule in rules:
        selected = [column for column in columns if _matches_field(column, rule.field_name)]
        for column in selected:
            if rule.rule_type == "allowed_values":
                unsupported += 1
                continue
            if (
                rule.rule_type == "numeric_range"
                and profiles.get(column.id) is not None
                and profiles[column.id].suppressed
                and (column.minimum_value is None or column.maximum_value is None)
            ):
                unsupported += 1
                continue
            evaluated += 1
            issue_code, affected = _evaluate(rule, column, profiles.get(column.id))
            if issue_code:
                if issue_code == "PROFILE_SUMMARY_UNAVAILABLE":
                    unsupported += 1
                    evaluated -= 1
                    continue
                db.add(
                    GovernanceQualityIssue(
                        run_id=run.id,
                        rule_id=rule.id,
                        column_id=column.id,
                        issue_code=issue_code,
                        affected_records=affected,
                    )
                )
                issue_count += 1

    run.rules_evaluated = evaluated
    run.issues_found = issue_count
    run.summary = {
        "dataset_version": version.version_number,
        "columns_profiled": len(columns),
        "enabled_rules": len(rules),
        "evaluations": evaluated,
        "unsupported_evaluations": unsupported,
        "issue_count": issue_count,
        "source_mutated": False,
        "basis": "stored catalogue profile statistics",
    }
    if evaluated == 0 and unsupported:
        run.status = "unsupported_rules"
    elif evaluated == 0:
        run.status = "no_rules_configured"
    else:
        run.status = "completed_with_findings" if issue_count else "completed"
    run.completed_at = datetime.now(UTC)
    if evaluated:
        dataset.quality_status = "requires_review" if issue_count else "assessed"
    return run
