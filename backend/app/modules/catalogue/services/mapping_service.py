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
        "aliases": ["indicator id", "indicator identifier", "performance indicator", "kpi id"],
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

SUMMARY_WORKSHEET_NAMES = {"dashboard", "dashboard summary", "summary", "programme summary"}


def is_summary_worksheet(name: str) -> bool:
    return re.sub(r"\s+", " ", name.strip().casefold()) in SUMMARY_WORKSHEET_NAMES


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
        # In CHIETA APP workbooks the annual target column is headed by the
        # financial-year label (for example, "2026/27"), while the cells hold
        # target values. Treat that year-shaped header as an annual target.
        if re.fullmatch(r"20\d{2} \d{2}(?: \d{2})?", normalized) and any(
            field["canonical_field"] == "annual_target" for field in fields
        ):
            proposals.append(
                {
                    "source_column": name,
                    "canonical_field": "annual_target",
                    "match_score": 1.0,
                    "status": "suggested",
                    "user_confirmation_required": True,
                }
            )
            continue
        # Some approved APP workbooks leave the indicator-name header blank;
        # profiling labels that source as "Column 2" beside "Performance Indicator".
        if (
            normalized == "column 2"
            and any(
                normalise_field(str(item.get("original_name", ""))) == "performance indicator"
                for item in source_columns
            )
            and any(field["canonical_field"] == "indicator_name" for field in fields)
        ):
            proposals.append(
                {
                    "source_column": name,
                    "canonical_field": "indicator_name",
                    "match_score": 1.0,
                    "status": "suggested",
                    "user_confirmation_required": True,
                }
            )
            continue
        quarter_metric = re.fullmatch(r"(?:q([1-4])|quarter ([1-4])) (target|actual)", normalized)
        if quarter_metric:
            canonical = "period_target" if quarter_metric.group(3) == "target" else "period_actual"
            if any(field["canonical_field"] == canonical for field in fields):
                proposals.append(
                    {
                        "source_column": name,
                        "canonical_field": canonical,
                        "match_score": 1.0,
                        "status": "suggested",
                        "user_confirmation_required": True,
                    }
                )
                continue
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
    satisfied_required_fields: set[str] | None = None,
    source_groups: dict[str, str] | None = None,
    summary_groups: set[str] | None = None,
) -> list[str]:
    known_targets = {str(field["canonical_field"]) for field in template_fields}
    errors: list[str] = []
    unknown_sources = set(mappings) - source_names
    if unknown_sources:
        errors.append("A mapping references a column outside the selected worksheets.")
    group_for_source = source_groups or {source: "all" for source in source_names}
    mapped_by_group: dict[str, list[str]] = {
        group_for_source.get(source, "all"): [] for source in source_names
    }
    for source, value in mappings.items():
        if value and source in source_names:
            mapped_by_group.setdefault(group_for_source.get(source, "all"), []).append(value)
    duplicate_groups = []
    for group, values in mapped_by_group.items():
        if group in (summary_groups or set()):
            continue
        # Wide APP workbooks contain one target and actual column per quarter.
        # Keep the repeated canonical designation so the source headers remain
        # available to the period-aware APP parser.
        duplicates = sorted(
            {
                value
                for value in values
                if value not in {"period_target", "period_actual"} and values.count(value) > 1
            }
        )
        if duplicates:
            duplicate_groups.append(f"{group}: {', '.join(duplicates)}")
    if duplicate_groups:
        errors.append(
            "A canonical field can be mapped only once per selected worksheet. "
            f"Duplicates: {'; '.join(duplicate_groups)}."
        )
    mapped_values = {value for values in mapped_by_group.values() for value in values}
    if mapped_values - known_targets:
        errors.append("A mapping references a field outside the selected template.")
    required = {
        str(field["canonical_field"])
        for field in template_fields
        if bool(field.get("required", False))
    } - (satisfied_required_fields or set())
    missing_by_group = [
        required - set(values)
        for group, values in mapped_by_group.items()
        if group not in (summary_groups or set())
    ]
    if any(missing_by_group):
        errors.append("Map all required template fields before submitting the dataset.")
    return errors
