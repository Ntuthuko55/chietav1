"""Configurable APP workbook extraction with original cell provenance."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ALIASES: dict[str, set[str]] = {
    "indicator_id": {
        "indicator id",
        "indicator identifier",
        "indicator code",
        "indicator number",
        "performance indicator",
    },
    "indicator_name": {"indicator name", "indicator description", "indicator"},
    "programme": {"programme", "strategic programme", "program"},
    "category": {"category", "programme category", "subcategory"},
    "unit": {"unit", "unit of measure", "measurement unit"},
    "calculation_method": {"calculation method", "aggregation method", "methodology"},
    "annual_target": {"annual target", "year target", "annual target 2026/27"},
    "q1_target": {"q1 target", "quarter 1 target", "quarterly target q1"},
    "q2_target": {"q2 target", "quarter 2 target", "quarterly target q2"},
    "q3_target": {"q3 target", "quarter 3 target", "quarterly target q3"},
    "q4_target": {"q4 target", "quarter 4 target", "quarterly target q4"},
    "q1_actual": {"q1 actual", "quarter 1 actual", "quarterly actual q1"},
    "q2_actual": {"q2 actual", "quarter 2 actual", "quarterly actual q2"},
    "q3_actual": {"q3 actual", "quarter 3 actual", "quarterly actual q3"},
    "q4_actual": {"q4 actual", "quarter 4 actual", "quarterly actual q4"},
    "cumulative_actual": {"cumulative actual", "six month actual", "6 month actual"},
    "baseline_value": {"baseline", "baseline value"},
    "reported_variance": {"reported variance", "variance"},
    "reported_achievement_percentage": {
        "reported achievement percentage",
        "achievement %",
        "achievement percentage",
    },
    "reported_status": {"reported status", "status", "performance status"},
    "excel_error": {"formula audit", "excel error", "formula result"},
    "reported_cumulative_actual": {"reported cumulative actual", "reported six month actual"},
}

SUMMARY_NAMES = {"dashboard summary", "summary", "programme summary", "dashboard"}


def _normalise(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower().replace("_", " "))


def _programme_name(rows: list[tuple[Any, ...]], sheet_title: str) -> str:
    for row in rows[:5]:
        for value in row:
            text = re.sub(r"\s+", " ", str(value or "").strip())
            match = re.match(r"^programme\s+\d+\s*[:\-–]?\s*(.+)$", text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
    return sheet_title


def _header_row(
    rows: list[tuple[Any, ...]], mapping: dict[str, Any]
) -> tuple[int, dict[int, str]] | None:
    explicit = mapping.get("header_row")
    aliases = {field: set(values) for field, values in ALIASES.items()}
    for field, values in mapping.get("aliases", {}).items():
        aliases.setdefault(field, set()).update(values)
    reverse = {_normalise(alias): field for field, values in aliases.items() for alias in values}
    candidates = (
        [(int(explicit) - 1, rows[int(explicit) - 1])]
        if explicit and 0 < int(explicit) <= len(rows)
        else list(enumerate(rows[:40]))
    )
    for index, row in candidates:
        columns: dict[int, str] = {}
        for column, value in enumerate(row, start=1):
            canonical = reverse.get(_normalise(value))
            if canonical is None and re.fullmatch(
                r"20\d{2}/(?:\d{2}|20\d{2})", str(value or "").strip()
            ):
                canonical = "annual_target"
            if canonical:
                columns[column] = canonical
            if (
                _normalise(value) == "performance indicator"
                and column < len(row)
                and row[column] in (None, "")
            ):
                columns[column + 1] = "indicator_name"
        if explicit and index + 1 != int(explicit):
            continue
        if "columns" in mapping:
            columns = {int(position): field for position, field in mapping["columns"].items()}
        if "indicator_id" in columns.values() and len(columns) >= 3:
            return index + 1, columns
    return None


def parse_workbook(path: Path, mapping: dict[str, Any] | None = None) -> dict[str, Any]:
    config = mapping or {}
    workbook = load_workbook(path, read_only=False, data_only=False, keep_links=False)
    cached = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    records: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    layouts: list[dict[str, Any]] = []
    source_metadata: dict[str, str] = {}
    worksheet_count = len(workbook.sheetnames)
    try:
        selected = config.get("worksheets", {})
        selected_sheets = {_normalise(value) for value in selected.get("selected_sheets", [])}
        for sheet_index, sheet in enumerate(workbook.worksheets):
            if _normalise(sheet.title) == "source metadata":
                for row in sheet.iter_rows(min_row=1, max_col=2, values_only=True):
                    if len(row) == 2 and row[0] is not None:
                        source_metadata[str(row[0]).strip()] = str(row[1] or "").strip()
                continue
            if sheet.sheet_state != "visible":
                continue
            if selected_sheets and _normalise(sheet.title) not in selected_sheets:
                continue
            rows = list(sheet.iter_rows(values_only=True))
            name = _normalise(sheet.title)
            if name in SUMMARY_NAMES or name in {
                _normalise(x) for x in selected.get("summary_sheets", [])
            }:
                headers = {_normalise(x): i for i, x in enumerate(rows[0], start=1)} if rows else {}
                for row_index, values in enumerate(rows[1:], start=2):
                    if not any(v is not None for v in values):
                        continue
                    row = {
                        key: values[index - 1] if index - 1 < len(values) else None
                        for key, index in headers.items()
                    }
                    summary_cells: dict[str, dict[str, Any]] = {}
                    for field, header in (
                        ("programme", "programme"),
                        ("indicator_count", "indicator count"),
                        ("baseline_total", "baseline total"),
                        ("cumulative_actual_total", "cumulative actual total"),
                        ("ahead_count", "ahead count"),
                    ):
                        column = headers.get(header)
                        if column:
                            cell = sheet.cell(row_index, column)
                            ref = {
                                "worksheet_name": sheet.title,
                                "worksheet_index": sheet_index,
                                "cell_address": cell.coordinate,
                                "row_number": row_index,
                                "column_number": column,
                                "original_value": cell.value,
                                "original_formula": cell.value if cell.data_type == "f" else None,
                                "parsed_value": cell.value,
                                "transformation_method": "summary header mapping",
                                "field": field,
                            }
                            summary_cells[field] = ref
                            evidence.append(ref)
                    summaries.append(
                        {
                            "programme": row.get("programme"),
                            "indicator_count": row.get("indicator count"),
                            "baseline_total": row.get("baseline total"),
                            "cumulative_actual_total": row.get("cumulative actual total"),
                            "ahead_count": row.get("ahead count"),
                            "values": row,
                            "source": {
                                "worksheet_name": sheet.title,
                                "worksheet_index": sheet_index,
                                "row_number": row_index,
                                "cells": summary_cells,
                            },
                        }
                    )
                continue
            sheet_config = {**config, **config.get("sheet_mappings", {}).get(sheet.title, {})}
            found = _header_row(rows, sheet_config)
            if not found:
                layouts.append(
                    {
                        "worksheet_name": sheet.title,
                        "worksheet_index": sheet_index,
                        "status": "unmapped",
                        "missing_required_fields": config.get(
                            "required_fields", ["indicator_id", "indicator_name", "annual_target"]
                        ),
                    }
                )
                continue
            header_row, columns = found
            required = set(
                config.get("required_fields", ["indicator_id", "indicator_name", "annual_target"])
            )
            mapped = set(columns.values())
            missing = sorted(required - mapped)
            layouts.append(
                {
                    "worksheet_name": sheet.title,
                    "worksheet_index": sheet_index,
                    "header_row": header_row,
                    "status": "drift" if missing else "mapped",
                    "mapped_fields": sorted(mapped),
                    "missing_required_fields": missing,
                }
            )
            if missing:
                issues.append(
                    {
                        "code": "LAYOUT_DRIFT",
                        "worksheet_name": sheet.title,
                        "missing_required_fields": missing,
                    }
                )
            cached_sheet = cached[sheet.title]
            for row_index in range(header_row + 1, len(rows) + 1):
                source_row = rows[row_index - 1]
                if not any(value is not None for value in source_row):
                    continue
                record: dict[str, Any] = {"programme": _programme_name(rows, sheet.title)}
                record_evidence: dict[str, dict[str, Any]] = {}
                for column, field in columns.items():
                    cell = sheet.cell(row_index, column)
                    cached_cell = cached_sheet.cell(row_index, column)
                    original = cell.value
                    parsed = cached_cell.value if cell.data_type == "f" else original
                    ref = {
                        "worksheet_name": sheet.title,
                        "worksheet_index": sheet_index,
                        "cell_address": cell.coordinate,
                        "row_number": row_index,
                        "column_number": column,
                        "original_value": original,
                        "original_formula": original if cell.data_type == "f" else None,
                        "parsed_value": parsed,
                        "transformation_method": "header mapping",
                    }
                    record[field] = parsed
                    record_evidence[field] = ref
                    evidence.append(
                        {
                            **ref,
                            "field": field,
                            "formula_state": (
                                "formula_cached"
                                if cell.data_type == "f" and parsed is not None
                                else "formula_value_unavailable"
                                if cell.data_type == "f"
                                else "formula_error"
                                if cell.data_type == "e"
                                else "value"
                            ),
                            "data_origin": source_metadata.get("data_origin", "UNCLASSIFIED"),
                        }
                    )
                    if cell.data_type == "e" or (
                        isinstance(original, str)
                        and original.strip().upper()
                        in {"#REF!", "#DIV/0!", "#VALUE!", "#N/A", "#NAME?", "#NUM!", "#NULL!"}
                    ):
                        record.setdefault("formula_errors", []).append(
                            {"value": str(original), **ref}
                        )
                    elif cell.data_type == "f" and parsed is None:
                        record.setdefault("formula_errors", []).append(
                            {"value": "formula_value_unavailable", **ref}
                        )
                indicator_name = str(record.get("indicator_name") or "").strip().casefold()
                row_type = str(record.get("row_type") or "").strip().casefold()
                excluded_labels = {
                    "total",
                    "subtotal",
                    "baseline",
                    "programme total",
                    "category total",
                    "grand total",
                }
                if (
                    row_type in {"category", "subtotal", "total"}
                    or indicator_name in excluded_labels
                ):
                    continue
                if not record.get("indicator_id") and not record.get("indicator_name"):
                    continue
                record["source"] = {
                    "worksheet_name": sheet.title,
                    "worksheet_index": sheet_index,
                    "row_number": row_index,
                    "cells": record_evidence,
                }
                records.append(record)
    finally:
        workbook.close()
        cached.close()
    expected_sheets = config.get("worksheets", {}).get("programme_sheets")
    drift = bool(issues) or any(layout.get("status") == "unmapped" for layout in layouts)
    if expected_sheets:
        existing = {_normalise(x["worksheet_name"]) for x in layouts}
        missing = sorted(set(map(_normalise, expected_sheets)) - existing)
        if missing:
            drift = True
            issues.append({"code": "WORKSHEET_LAYOUT_DRIFT", "missing_worksheets": missing})
    return {
        "records": records,
        "summaries": summaries,
        "evidence": evidence,
        "metadata": {
            "filename": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "worksheet_count": worksheet_count,
            "record_count": len(records),
            "programme_count": len({str(r.get("programme")) for r in records}),
            "data_origin": source_metadata.get("data_origin", "UNCLASSIFIED"),
            "financial_year": source_metadata.get("financial_year"),
            "reporting_period": source_metadata.get("reporting_period"),
        },
        "layout": layouts,
        "layout_drift": drift,
        "issues": issues,
    }
