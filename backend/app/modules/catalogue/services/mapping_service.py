"""Suggestion-only field mapping for approved catalogue templates."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

APP_MAPPING_FIELDS = (
    {
        "canonical_field": "financial_year",
        "aliases": ["financial year", "fy", "year"],
        "expected_type": "text",
        "required": True,
        "position": 1,
    },
    {
        "canonical_field": "reporting_period",
        "aliases": ["period", "quarter", "reporting quarter"],
        "expected_type": "text",
        "required": True,
        "position": 2,
    },
    {
        "canonical_field": "programme",
        "aliases": ["programme name", "programme", "intervention"],
        "expected_type": "category",
        "required": False,
        "position": 3,
    },
    {
        "canonical_field": "indicator_id",
        "aliases": ["indicator id", "indicator identifier", "kpi id"],
        "expected_type": "identifier",
        "required": True,
        "position": 4,
    },
    {
        "canonical_field": "indicator_code",
        "aliases": ["indicator code", "kpi code", "measure code"],
        "expected_type": "identifier",
        "required": False,
        "position": 5,
    },
    {
        "canonical_field": "indicator_name",
        "aliases": ["indicator", "indicator name", "measure"],
        "expected_type": "text",
        "required": True,
        "position": 6,
    },
    {
        "canonical_field": "baseline",
        "aliases": ["baseline", "starting value"],
        "expected_type": "decimal",
        "required": False,
        "position": 7,
    },
    {
        "canonical_field": "annual_target",
        "aliases": ["annual target", "year target"],
        "expected_type": "decimal",
        "required": True,
        "position": 8,
    },
    {
        "canonical_field": "period_target",
        "aliases": ["quarter target", "period target", "target"],
        "expected_type": "decimal",
        "required": True,
        "position": 9,
    },
    {
        "canonical_field": "period_actual",
        "aliases": ["actual", "actual value", "period actual", "achievement"],
        "expected_type": "decimal",
        "required": True,
        "position": 10,
    },
    {
        "canonical_field": "unit_of_measure",
        "aliases": ["unit", "unit of measure", "measure unit"],
        "expected_type": "text",
        "required": False,
        "position": 11,
    },
    {
        "canonical_field": "responsible_unit",
        "aliases": ["responsible unit", "department", "business unit"],
        "expected_type": "category",
        "required": False,
        "position": 12,
    },
    {
        "canonical_field": "evidence_reference",
        "aliases": ["evidence", "evidence reference", "source reference"],
        "expected_type": "text",
        "required": False,
        "position": 13,
    },
)

GENERIC_MAPPING_FIELDS = (
    {
        "canonical_field": "record_identifier",
        "aliases": ["record id", "record identifier", "row id"],
        "expected_type": "identifier",
        "required": False,
        "position": 1,
    },
    {
        "canonical_field": "entity_name",
        "aliases": ["entity", "organisation", "provider", "name"],
        "expected_type": "text",
        "required": False,
        "position": 2,
    },
    {
        "canonical_field": "reporting_period",
        "aliases": ["period", "quarter", "reporting period"],
        "expected_type": "text",
        "required": False,
        "position": 3,
    },
    {
        "canonical_field": "measure_name",
        "aliases": ["measure", "indicator", "metric"],
        "expected_type": "text",
        "required": False,
        "position": 4,
    },
    {
        "canonical_field": "value",
        "aliases": ["value", "result", "amount"],
        "expected_type": "decimal",
        "required": False,
        "position": 5,
    },
    {
        "canonical_field": "unit_of_measure",
        "aliases": ["unit", "measure unit"],
        "expected_type": "text",
        "required": False,
        "position": 6,
    },
)


def normalise_field(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def suggest_mappings(
    source_columns: list[dict[str, object]], template_fields: list[dict[str, object]]
) -> list[dict[str, object]]:
    """Suggest unique alias/exact matches, leaving ambiguous and weak matches for review."""
    fields = []
    for field in template_fields:
        aliases = [str(alias) for alias in field.get("aliases", [])]
        aliases.append(str(field["canonical_field"]))
        fields.append(
            {
                "canonical_field": str(field["canonical_field"]),
                "aliases": {normalise_field(alias) for alias in aliases if alias.strip()},
                "required": bool(field.get("required", False)),
            }
        )
    proposals: list[dict[str, object]] = []
    for column in source_columns:
        name = str(column.get("original_name", ""))
        normalized = normalise_field(name)
        ranked = []
        for field in fields:
            score = max(
                (SequenceMatcher(None, normalized, alias).ratio() for alias in field["aliases"]),
                default=0,
            )
            ranked.append((score, field["canonical_field"]))
        ranked.sort(reverse=True)
        best_score, best_field = ranked[0] if ranked else (0.0, None)
        ambiguous = len(ranked) > 1 and abs(best_score - ranked[1][0]) < 0.08
        matched = best_field if best_score >= 0.86 and not ambiguous else None
        proposals.append(
            {
                "source_column": name,
                "canonical_field": matched,
                "match_score": round(best_score, 3) if matched else None,
                "status": "suggested" if matched else ("ambiguous" if ambiguous else "unmapped"),
                "user_confirmation_required": True,
            }
        )
    return proposals


def validate_mappings(
    mappings: dict[str, str | None],
    source_names: set[str],
    template_fields: list[dict[str, object]],
) -> list[str]:
    known_targets = {str(field["canonical_field"]) for field in template_fields}
    errors: list[str] = []
    unknown_sources = set(mappings) - source_names
    if unknown_sources:
        errors.append("A mapping references a column outside the selected worksheets.")
    values = [value for value in mappings.values() if value]
    if len(values) != len(set(values)):
        errors.append("A canonical field can be mapped only once per selected worksheet.")
    if set(values) - known_targets:
        errors.append("A mapping references a field outside the selected template.")
    required = {
        str(field["canonical_field"])
        for field in template_fields
        if bool(field.get("required", False))
    }
    missing = required - set(values)
    if missing:
        errors.append("Map all required template fields before submitting the dataset.")
    return errors
