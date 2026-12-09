"""Streaming, value-free structural profiling for CSV and Excel sources."""

from __future__ import annotations

import csv
import hashlib
import hmac
import math
import secrets
import sqlite3
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook

from app.modules.catalogue.services.file_validation_service import FileValidationError
from app.modules.catalogue.services.sensitivity_service import sensitivity_suggestions

EXCEL_ERRORS = {"#REF!", "#DIV/0!", "#VALUE!", "#N/A", "#NAME?", "#NUM!", "#NULL!"}


def _as_string(value: object) -> str:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _numeric(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        if cleaned.endswith("%"):
            cleaned = cleaned[:-1]
        try:
            number = float(cleaned)
            return number if math.isfinite(number) else None
        except ValueError:
            return None
    return None


def infer_data_type(column_name: str, samples: list[object]) -> str:
    name = column_name.strip().lower()
    values = [value for value in samples if value is not None and str(value).strip()]
    if any(token in name for token in ("comment", "narrative", "description", "notes", "address")):
        return "free_text"
    if any(token in name for token in ("id", "identifier", "number", "code", "reference")):
        return "identifier"
    if not values:
        return "text"
    if all(isinstance(value, bool) for value in values):
        return "boolean"
    if all(isinstance(value, (datetime, date)) for value in values):
        return "date"
    numeric_values = [_numeric(value) for value in values]
    if all(value is not None for value in numeric_values):
        if "%" in name or "percent" in name or "percentage" in name:
            return "percentage"
        if all(float(value).is_integer() for value in numeric_values if value is not None):
            return "integer"
        return "decimal"
    distinct = len({str(value).strip().casefold() for value in values})
    if distinct <= 30 and distinct <= max(2, len(values) // 4):
        return "category"
    return "text"


def _row_is_empty(values: Iterable[object]) -> bool:
    return all(value is None or (isinstance(value, str) and not value.strip()) for value in values)


def _row_is_subheader(values: Iterable[object]) -> bool:
    labels = {
        "target",
        "annual target",
        "actual",
        "variance",
        "status",
        "achieved",
        "% achieved",
        "percentage achieved",
    }
    populated = [
        " ".join(str(value).strip().casefold().split())
        for value in values
        if value is not None and str(value).strip()
    ]
    return bool(populated) and all(value in labels for value in populated)


def _hash_value(value: object, key: bytes) -> str:
    encoded = f"{type(value).__name__}:{_as_string(value)}".encode("utf-8", "replace")
    return hmac.new(key, encoded, hashlib.sha256).hexdigest()


def _header_names(header: list[object]) -> list[str]:
    names: list[str] = []
    for index, value in enumerate(header, start=1):
        name = str(value).strip() if value is not None else ""
        names.append(name[:240] or f"Column {index}")
    return names


def _profile_rows(
    rows_factory: Callable[[], Iterable[list[object]]],
    cell_rows_factory: Callable[[], Iterable[list[object]]],
    *,
    header_row: int,
    worksheet_name: str,
    worksheet_index: int,
) -> dict[str, object]:
    header: list[object] | None = None
    record_count = 0
    blank_rows = 0
    errors_by_column: list[Counter[str]] = []
    formula_counts: list[int] = []
    missing_counts: list[int] = []
    blank_counts: list[int] = []
    nonempty_counts: list[int] = []
    numeric_sums: list[float] = []
    numeric_counts: list[int] = []
    minimums: list[float | None] = []
    maximums: list[float | None] = []
    detected_samples: list[list[object]] = []
    headers: list[str] = []
    error_rows: list[dict[str, object]] = []
    excel_error_count = 0
    width = 0

    # The source iterator is streamed. Only the bounded inference sample and one row stay in memory.
    cell_rows = iter(cell_rows_factory())
    for row_number, values in enumerate(rows_factory(), start=1):
        cells = next(cell_rows, [])
        if row_number < header_row:
            continue
        if row_number == header_row:
            header = list(values)
            headers = _header_names(header)
            width = len(headers)
            errors_by_column = [Counter() for _ in range(width)]
            formula_counts = [0] * width
            missing_counts = [0] * width
            blank_counts = [0] * width
            nonempty_counts = [0] * width
            numeric_sums = [0.0] * width
            numeric_counts = [0] * width
            minimums = [None] * width
            maximums = [None] * width
            detected_samples = [[] for _ in range(width)]
            continue
        if header is None:
            continue
        if len(values) > width:
            extra = len(values) - width
            width = len(values)
            headers.extend(f"Column {index + 1}" for index in range(len(headers), width))
            errors_by_column.extend(Counter() for _ in range(extra))
            formula_counts.extend([0] * extra)
            # Earlier records had no cells in columns first encountered on this row.
            missing_counts.extend([record_count] * extra)
            blank_counts.extend([0] * extra)
            nonempty_counts.extend([0] * extra)
            numeric_sums.extend([0.0] * extra)
            numeric_counts.extend([0] * extra)
            minimums.extend([None] * extra)
            maximums.extend([None] * extra)
            detected_samples.extend([] for _ in range(extra))
        padded = list(values) + [None] * max(0, width - len(values))
        padded_cells = list(cells) + [None] * max(0, width - len(cells))
        if _row_is_empty(padded):
            blank_rows += 1
            continue
        if _row_is_subheader(padded):
            continue
        record_count += 1
        for index in range(width):
            value = padded[index]
            cell = padded_cells[index]
            data_type = getattr(cell, "data_type", None)
            if data_type == "f":
                formula_counts[index] += 1
                continue
            if data_type == "e" or (isinstance(value, str) and value in EXCEL_ERRORS):
                errors_by_column[index][str(value)] += 1
                excel_error_count += 1
                if len(error_rows) < 5_000:
                    error_rows.append(
                        {
                            "worksheet": worksheet_name,
                            "worksheet_index": worksheet_index,
                            "row": row_number,
                            "column": index + 1,
                            "error": str(value),
                        }
                    )
                continue
            if value is None:
                missing_counts[index] += 1
                continue
            if isinstance(value, str) and not value.strip():
                blank_counts[index] += 1
                continue
            nonempty_counts[index] += 1
            if len(detected_samples[index]) < 500:
                detected_samples[index].append(value)
            numeric = _numeric(value)
            if numeric is not None:
                numeric_sums[index] += numeric
                numeric_counts[index] += 1
                minimums[index] = (
                    numeric if minimums[index] is None else min(minimums[index], numeric)
                )
                maximums[index] = (
                    numeric if maximums[index] is None else max(maximums[index], numeric)
                )

    if header is None:
        header = []
        headers = []
        errors_by_column = []
        formula_counts = []
        missing_counts = []
        blank_counts = []
        nonempty_counts = []
        numeric_sums = []
        numeric_counts = []
        minimums = []
        maximums = []
        detected_samples = []
    width = max(width, len(headers))

    # SQLite stores hashes instead of raw cells to keep uniqueness profiling bounded.
    distinct_counts = [0] * width
    numeric_medians: list[float | None] = [None] * width
    distinct_key = secrets.token_bytes(32)
    sensitive_indices = {
        index
        for index in range(width)
        if sensitivity_suggestions(
            headers[index] if index < len(headers) else f"Column {index + 1}",
            detected_samples[index] if index < len(detected_samples) else [],
        )
        or infer_data_type(
            headers[index] if index < len(headers) else f"Column {index + 1}",
            detected_samples[index] if index < len(detected_samples) else [],
        )
        == "identifier"
    }
    with tempfile.TemporaryDirectory(prefix="chieta-profile-") as temporary_directory:
        database = sqlite3.connect(Path(temporary_directory) / "distinct.sqlite3")
        database.execute(
            "CREATE TABLE seen (column_index INTEGER NOT NULL, value_hash TEXT NOT NULL, "
            "numeric_value REAL, PRIMARY KEY (column_index, value_hash)) WITHOUT ROWID"
        )
        database.execute(
            "CREATE TABLE numbers (column_index INTEGER NOT NULL, value REAL NOT NULL)"
        )
        # A second streaming pass calculates exact uniqueness without retaining source values.
        second_cells = iter(cell_rows_factory())
        for row_number, values in enumerate(rows_factory(), start=1):
            cells = next(second_cells, [])
            if row_number <= header_row or _row_is_empty(values) or _row_is_subheader(values):
                continue
            padded = list(values) + [None] * max(0, width - len(values))
            padded_cells = list(cells) + [None] * max(0, width - len(cells))
            for index, value in enumerate(padded[:width]):
                cell_type = getattr(padded_cells[index], "data_type", None)
                if value is None or (
                    isinstance(value, str) and (not value.strip() or value in EXCEL_ERRORS)
                ):
                    continue
                if cell_type in {"f", "e"}:
                    continue
                database.execute(
                    "INSERT OR IGNORE INTO seen(column_index, value_hash, numeric_value) "
                    "VALUES (?, ?, ?)",
                    (
                        index,
                        _hash_value(value, distinct_key),
                        None if index in sensitive_indices else _numeric(value),
                    ),
                )
                numeric = _numeric(value)
                if numeric is not None and index not in sensitive_indices:
                    database.execute(
                        "INSERT INTO numbers(column_index, value) VALUES (?, ?)", (index, numeric)
                    )
        distinct_counts = [
            int(
                database.execute(
                    "SELECT count(*) FROM seen WHERE column_index = ?", (index,)
                ).fetchone()[0]
            )
            for index in range(width)
        ]
        for index in range(width):
            if index in sensitive_indices:
                continue
            name = headers[index] if index < len(headers) else f"Column {index + 1}"
            if infer_data_type(
                name, detected_samples[index] if index < len(detected_samples) else []
            ) not in {
                "integer",
                "decimal",
                "percentage",
            }:
                continue
            count = int(
                database.execute(
                    "SELECT count(*) FROM numbers WHERE column_index = ?", (index,)
                ).fetchone()[0]
            )
            if not count:
                continue
            lower = (count - 1) // 2
            upper = count // 2
            values = database.execute(
                "SELECT value FROM numbers WHERE column_index = ? ORDER BY value LIMIT 2 OFFSET ?",
                (index, lower),
            ).fetchall()
            numeric_medians[index] = (
                (float(values[0][0]) + float(values[-1][0])) / 2
                if upper != lower
                else float(values[0][0])
            )
        database.close()

    columns: list[dict[str, object]] = []
    for index in range(width):
        name = headers[index] if index < len(headers) else f"Column {index + 1}"
        data_type = infer_data_type(
            name, detected_samples[index] if index < len(detected_samples) else []
        )
        suggestions = sensitivity_suggestions(
            name, detected_samples[index] if index < len(detected_samples) else []
        )
        suppress_numeric_summary = bool(suggestions) or data_type == "identifier"
        observed = nonempty_counts[index] if index < len(nonempty_counts) else 0
        distinct = distinct_counts[index] if index < len(distinct_counts) else 0
        numeric_count = numeric_counts[index] if index < len(numeric_counts) else 0
        errors = dict(errors_by_column[index]) if index < len(errors_by_column) else {}
        columns.append(
            {
                "position": index + 1,
                "original_name": name,
                "canonical_field_name": None,
                "inferred_type": data_type,
                "total_records": record_count,
                "missing_values": missing_counts[index] if index < len(missing_counts) else 0,
                "blank_cells": blank_counts[index] if index < len(blank_counts) else 0,
                "missing_percent": round(100 * missing_counts[index] / max(record_count, 1), 2),
                "distinct_count": distinct,
                "duplicate_values": max(0, observed - distinct),
                "minimum_value": None
                if suppress_numeric_summary
                else (minimums[index] if index < len(minimums) else None),
                "maximum_value": None
                if suppress_numeric_summary
                else (maximums[index] if index < len(maximums) else None),
                "numeric_mean": None
                if suppress_numeric_summary or not numeric_count
                else round(numeric_sums[index] / numeric_count, 8),
                "numeric_median": None
                if suppress_numeric_summary
                else (numeric_medians[index] if index < len(numeric_medians) else None),
                "excel_errors": errors,
                "sensitivity": "unclassified",
                "treatment": "review",
                "sensitivity_suggestions": suggestions,
                "profiling_flags": [
                    flag
                    for flag, enabled in (
                        ("potential_personal_information", bool(suggestions)),
                        ("excel_errors", bool(errors)),
                        (
                            "formula_cells",
                            bool(formula_counts[index] if index < len(formula_counts) else 0),
                        ),
                    )
                    if enabled
                ],
                "formula_count": formula_counts[index] if index < len(formula_counts) else 0,
            }
        )
    return {
        "worksheet_name": worksheet_name,
        "worksheet_index": worksheet_index,
        "header_row": header_row,
        "record_count": record_count,
        "blank_rows": blank_rows,
        "column_count": width,
        "columns": columns,
        "excel_error_cells": error_rows,
        "excel_error_count": excel_error_count,
    }


def profile_file(
    path: Path,
    file_format: str,
    filename: str,
    selected_sheets: list[int],
    header_rows: dict[int, int] | None = None,
) -> dict[str, object]:
    headers = header_rows or {}
    sheets: list[dict[str, object]] = []
    try:
        if file_format == "csv":

            def csv_rows() -> Iterable[list[object]]:
                with path.open("r", encoding="utf-8-sig", newline="") as source:
                    yield from csv.reader(source)

            header_row = headers.get(0, 1)
            sheet = _profile_rows(
                csv_rows,
                csv_rows,
                header_row=header_row,
                worksheet_name=Path(filename).stem[:180] or "CSV file",
                worksheet_index=0,
            )
            if 0 in selected_sheets:
                sheets.append(sheet)
        else:
            workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
            try:
                for index, worksheet in enumerate(workbook.worksheets):
                    if index not in selected_sheets:
                        continue

                    def rows(worksheet=worksheet) -> Iterable[list[object]]:
                        return worksheet.iter_rows(values_only=True)

                    def cell_rows(worksheet=worksheet) -> Iterable[list[object]]:
                        return worksheet.iter_rows(values_only=False)

                    preview = list(worksheet.iter_rows(min_row=1, max_row=10, values_only=True))
                    detected_header = headers.get(index)
                    if detected_header is None:
                        from app.modules.catalogue.services.workbook_service import (
                            detect_header_row,
                        )

                        detected_header = detect_header_row([list(row) for row in preview])
                    sheet = _profile_rows(
                        rows,
                        cell_rows,
                        header_row=detected_header,
                        worksheet_name=worksheet.title,
                        worksheet_index=index,
                    )
                    sheets.append(sheet)
            finally:
                workbook.close()
    except (OSError, ValueError, csv.Error) as exc:
        raise FileValidationError(
            "PROFILE_READ_FAILED", "The selected worksheet could not be profiled safely."
        ) from exc
    all_errors = [error for sheet in sheets for error in sheet["excel_error_cells"]]
    return {
        "sheets": sheets,
        "record_count": sum(int(sheet["record_count"]) for sheet in sheets),
        "worksheet_count": len(sheets),
        "column_count": sum(int(sheet["column_count"]) for sheet in sheets),
        "excel_error_count": sum(int(sheet["excel_error_count"]) for sheet in sheets),
        "excel_error_cells": all_errors,
        "structural_status": (
            "passed_with_warnings"
            if all_errors
            or any(
                int(column.get("formula_count", 0))
                for sheet in sheets
                for column in sheet["columns"]
            )
            else "passed"
        ),
    }
