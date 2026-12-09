"""APP processing orchestration shared by the versioned API and rule tests."""

from __future__ import annotations

import re
from typing import Any

from app.modules.catalogue.models import DatasetColumn, DatasetWorksheet, MappingTemplateField
from app.modules.performance.engine import evaluate, parse_narrative, parse_workbook
from app.modules.performance.engine.workbook_parser import ALIASES, SUMMARY_NAMES

FIELD_ALIASES = {
    "baseline": "baseline_value",
    "unit_of_measure": "unit",
    "period_actual": "period_actual",
    "period_target": "period_target",
}


def mapping_configuration(
    fields: list[MappingTemplateField],
    selected_sheet_names: list[str],
    reporting_period: str,
    source_mappings: list[dict[str, str | None]] | None = None,
    *,
    worksheets: list[DatasetWorksheet] | None = None,
    columns: list[DatasetColumn] | None = None,
) -> dict[str, Any]:
    period = reporting_period.upper()
    if period not in {"Q1", "Q2", "Q3", "Q4"}:
        period = "Q2"
    target_field = f"{period.lower()}_target"
    actual_field = f"{period.lower()}_actual"
    aliases: dict[str, set[str]] = {}
    required: set[str] = {"indicator_id", "indicator_name", "annual_target"}
    source_aliases: dict[str, set[str]] = {}
    for item in source_mappings or []:
        canonical = item.get("canonical_field")
        source_name = item.get("source_column")
        if canonical and source_name:
            source_aliases.setdefault(canonical, set()).add(source_name)
    for field in fields:
        canonical = FIELD_ALIASES.get(field.canonical_field, field.canonical_field)
        field_aliases = {str(alias) for alias in (field.aliases or [])}
        field_aliases.update(source_aliases.get(field.canonical_field, set()))
        if canonical in {"period_target", "period_actual"}:
            for alias in field_aliases:
                normalised = re.sub(r"\s+", " ", alias.strip().casefold().replace("_", " "))
                quarter = re.search(r"\bq([1-4])\b|\bquarter\s*([1-4])\b", normalised)
                if quarter:
                    quarter_number = next(value for value in quarter.groups() if value)
                    measure = "target" if canonical == "period_target" else "actual"
                    period_field = f"q{quarter_number}_{measure}"
                elif "six month" in normalised or "six-month" in normalised:
                    if canonical == "period_actual":
                        period_field = "cumulative_actual"
                    else:
                        # Six-month targets do not represent a single quarter target.
                        continue
                else:
                    period_field = target_field if canonical == "period_target" else actual_field
                aliases.setdefault(period_field, set()).add(alias)
        elif canonical in ALIASES:
            aliases.setdefault(canonical, set()).update(field_aliases)
        if field.required:
            if canonical in {"period_target", "period_actual"}:
                required.add(target_field if canonical == "period_target" else actual_field)
            elif canonical in ALIASES:
                required.add(canonical)
    summary_sheets = [
        name for name in selected_sheet_names if name.strip().lower() in SUMMARY_NAMES
    ]
    programme_sheets = [name for name in selected_sheet_names if name not in summary_sheets]
    sheet_mappings = {}
    for sheet in worksheets or []:
        confirmed = {}
        for column in columns or []:
            if column.worksheet_id != sheet.id:
                continue
            canonical = FIELD_ALIASES.get(column.canonical_field_name, column.canonical_field_name)
            canonical = {"period_target": target_field, "period_actual": actual_field}.get(
                canonical, canonical
            )
            if canonical in ALIASES:
                confirmed[column.position] = canonical
        sheet_mappings[sheet.sheet_name] = {"header_row": sheet.header_row, "columns": confirmed}
    return {
        "aliases": {field: sorted(values) for field, values in aliases.items()},
        "required_fields": sorted(required),
        "sheet_mappings": sheet_mappings,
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
