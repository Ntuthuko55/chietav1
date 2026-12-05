"""Read-only worksheet discovery for CSV and XLSX files."""

from __future__ import annotations

import csv
import posixpath
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from openpyxl import load_workbook

from app.modules.catalogue.services.file_validation_service import FileValidationError

_MAIN_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PACKAGE_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _sheet_merge_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    with zipfile.ZipFile(path) as archive:
        workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {}
        for item in relationships.findall(f"{_PACKAGE_REL_NS}Relationship"):
            if item.attrib.get("TargetMode") == "External":
                continue
            target = item.attrib["Target"].lstrip("/")
            targets[item.attrib["Id"]] = (
                posixpath.normpath(target)
                if target.startswith("xl/")
                else posixpath.normpath(posixpath.join("xl", target))
            )
        for sheet in workbook.findall(f".//{_MAIN_NS}sheet"):
            rel_id = sheet.attrib.get(f"{_REL_NS}id", "")
            target = targets.get(rel_id, "")
            if target not in archive.namelist():
                continue
            xml = ElementTree.fromstring(archive.read(target))
            merged = xml.find(f"{_MAIN_NS}mergeCells")
            counts[sheet.attrib.get("name", "")] = len(merged or ())
    return counts


def detect_header_row(rows: list[list[object]], limit: int = 10) -> int:
    """Return a 1-based likely header row using non-empty cells in the first rows."""
    best_row = 1
    best_count = 0
    for index, row in enumerate(rows[:limit], start=1):
        count = sum(value is not None and str(value).strip() != "" for value in row)
        if count > best_count:
            best_row, best_count = index, count
    return best_row


def discover_csv(path: Path, filename: str) -> list[dict[str, object]]:
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        first_rows: list[list[str]] = []
        row_count = 0
        width = 0
        for row in reader:
            row_count += 1
            width = max(width, len(row))
            if len(first_rows) < 10:
                first_rows.append(row)
    header_row = detect_header_row(first_rows)
    return [
        {
            "sheet_name": Path(filename).stem[:180] or "CSV file",
            "sheet_index": 0,
            "hidden": False,
            "row_count": row_count,
            "column_count": width,
            "header_row": header_row,
            "merged_cell_count": 0,
            "formula_count": 0,
            "processing_status": "discovered" if width else "empty",
        }
    ]


def discover_xlsx(path: Path) -> list[dict[str, object]]:
    try:
        merge_counts = _sheet_merge_counts(path)
        workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    except (OSError, ValueError, zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise FileValidationError(
            "XLSX_READ_FAILED", "The workbook could not be opened safely."
        ) from exc
    results: list[dict[str, object]] = []
    try:
        for index, sheet in enumerate(workbook.worksheets):
            rows = list(sheet.iter_rows(min_row=1, max_row=10, values_only=False))
            values = [[cell.value for cell in row] for row in rows]
            header = detect_header_row(values)
            column_count = max((len(row) for row in values), default=0)
            formula_count = 0
            nonempty_rows = 0
            last_nonempty_row = 0
            actual_columns = 0
            for row_number, row in enumerate(sheet.iter_rows(values_only=False), start=1):
                if any(cell.value is not None for cell in row):
                    nonempty_rows += 1
                    last_nonempty_row = row_number
                    actual_columns = max(actual_columns, len(row))
                formula_count += sum(cell.data_type == "f" for cell in row)
            results.append(
                {
                    "sheet_name": sheet.title[:180],
                    "sheet_index": index,
                    "hidden": sheet.sheet_state != "visible",
                    "row_count": last_nonempty_row,
                    "column_count": max(column_count, actual_columns),
                    "header_row": header,
                    "merged_cell_count": merge_counts.get(sheet.title, 0),
                    "formula_count": formula_count,
                    "processing_status": "discovered" if nonempty_rows else "empty",
                }
            )
    finally:
        workbook.close()
    return results


def discover_worksheets(path: Path, file_format: str, filename: str) -> list[dict[str, object]]:
    if file_format == "csv":
        return discover_csv(path, filename)
    return discover_xlsx(path)
