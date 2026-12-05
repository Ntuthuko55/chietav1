"""APP processing orchestration shared by the versioned API and rule tests."""

from __future__ import annotations

from typing import Any

from app.modules.catalogue.models import MappingTemplateField
from app.modules.performance.engine import evaluate, parse_narrative, parse_workbook
from app.modules.performance.engine.workbook_parser import ALIASES, SUMMARY_NAMES

FIELD_ALIASES = {
    "baseline": "baseline_value",
    "unit_of_measure": "unit",
    "period_actual": "period_actual",
    "period_target": "period_target",
}


def mapping_configuration(
    fields: list[MappingTemplateField], selected_sheet_names: list[str], reporting_period: str
) -> dict[str, Any]:
    period = reporting_period.upper()
    if period not in {"Q1", "Q2", "Q3", "Q4"}:
        period = "Q2"
    target_field = f"{period.lower()}_target"
    actual_field = f"{period.lower()}_actual"
    aliases: dict[str, set[str]] = {}
    required: set[str] = {"indicator_id", "indicator_name", "annual_target"}
    for field in fields:
        canonical = FIELD_ALIASES.get(field.canonical_field, field.canonical_field)
        if canonical == "period_target":
            canonical = target_field
        elif canonical == "period_actual":
            canonical = actual_field
        if canonical not in ALIASES:
            continue
        aliases.setdefault(canonical, set()).update(str(alias) for alias in (field.aliases or []))
        if field.required:
            required.add(canonical)
    summary_sheets = [
        name for name in selected_sheet_names if name.strip().lower() in SUMMARY_NAMES
    ]
    programme_sheets = [name for name in selected_sheet_names if name not in summary_sheets]
    return {
        "aliases": {field: sorted(values) for field, values in aliases.items()},
        "required_fields": sorted(required),
        "worksheets": {
            "selected_sheets": selected_sheet_names,
            "summary_sheets": summary_sheets,
            "programme_sheets": programme_sheets,
        },
    }


def process_app_sources(
    workbook_path,
    *,
    mapping: dict[str, Any],
    narrative_path=None,
    reference_indicators: set[str] | None = None,
    context: dict[str, Any] | None = None,
    rules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    workbook = parse_workbook(workbook_path, mapping)
    narrative = parse_narrative(narrative_path, context) if narrative_path else None
    result = evaluate(
        workbook,
        narrative,
        rules=rules,
        reference_indicators=reference_indicators,
        context=context,
    )
    result["source_evidence"] = workbook.get("evidence", [])
    result["workbook_metadata"] = workbook.get("metadata", {})
    result["narrative_metadata"] = (narrative or {}).get("metadata", {})
    result["narrative_claims"] = (narrative or {}).get("claims", [])
    result["layout"] = workbook.get("layout", [])
    result["layout_issues"] = workbook.get("issues", [])
    return result
