"""Source-grounded XLSX and PDF reports for persisted validation runs."""

from __future__ import annotations

from io import BytesIO
from textwrap import wrap
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, dict)):
        value = str(value)
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def build_excel_report(report: dict[str, Any]) -> bytes:
    workbook = Workbook()
    info = workbook.active
    info.title = "Validation summary"
    summary = report["summary"]
    metadata = report["metadata"]
    info_rows = [
        ("Report", "APP validation and reconciliation"),
        ("Data origin", summary.get("data_origin")),
        (
            "Development label",
            "SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY"
            if summary.get("data_origin") == "SYNTHETIC"
            else "",
        ),
        ("Dataset", metadata.get("dataset_name")),
        ("Financial year", metadata.get("financial_year")),
        ("Reporting period", metadata.get("reporting_period")),
        ("Dataset version", metadata.get("dataset_version")),
        ("Source checksum", metadata.get("source_sha256")),
        ("Mapping template", metadata.get("mapping_template")),
        ("Rule set", f"{metadata.get('rule_set_name')} v{metadata.get('rule_set_version')}"),
        ("Completed at", metadata.get("completed_at")),
        ("Readiness", summary.get("readiness")),
        ("Indicators processed", summary.get("indicator_count")),
        ("Programmes found", summary.get("programme_count")),
        ("Findings", summary.get("finding_count")),
        ("Critical findings", summary.get("findings_by_severity", {}).get("CRITICAL", 0)),
        ("Warning findings", summary.get("findings_by_severity", {}).get("WARNING", 0)),
        ("Informational findings", summary.get("findings_by_severity", {}).get("INFO", 0)),
        ("Rules passed", summary.get("rules_passed")),
        ("Rules executed", summary.get("rules_total")),
        ("Readiness reasons", metadata.get("readiness_reasons")),
    ]
    info.append(["Field", "Value"])
    for row in info_rows:
        info.append([_cell_text(value) for value in row])

    dependencies = workbook.create_sheet("Dependencies")
    dependencies.append(["Source", "Required", "Status", "Dataset version", "Filename", "SHA-256"])
    for item in metadata.get("dependencies", summary.get("dependencies", [])):
        dependencies.append(
            [
                _cell_text(item.get("name")),
                _cell_text(item.get("required")),
                _cell_text(item.get("status")),
                _cell_text(item.get("dataset_version")),
                _cell_text(item.get("filename")),
                _cell_text(item.get("sha256")),
            ]
        )

    findings_sheet = workbook.create_sheet("Findings")
    findings_sheet.append(
        [
            "Discrepancy",
            "Rule",
            "Severity",
            "Dimension",
            "Status",
            "Programme",
            "Indicator",
            "Description",
            "Worksheet",
            "Cell",
            "Original value",
            "Formula",
            "Parsed value",
            "Action",
        ]
    )
    for finding in report.get("findings", []):
        evidence_items = finding.get("evidence") or [{}]
        for evidence in evidence_items:
            findings_sheet.append(
                [
                    _cell_text(finding.get("discrepancy_id")),
                    _cell_text(finding.get("rule_id")),
                    _cell_text(finding.get("severity")),
                    _cell_text(finding.get("dimension")),
                    _cell_text(finding.get("status")),
                    _cell_text(finding.get("programme")),
                    _cell_text(finding.get("indicator_id")),
                    _cell_text(finding.get("description")),
                    _cell_text(evidence.get("worksheet_name") or evidence.get("filename")),
                    _cell_text(evidence.get("cell_address") or evidence.get("paragraph_reference")),
                    _cell_text(evidence.get("original_value") or evidence.get("original_text")),
                    _cell_text(evidence.get("original_formula")),
                    _cell_text(evidence.get("parsed_value")),
                    _cell_text(finding.get("recommended_action")),
                ]
            )

    reconciliation = workbook.create_sheet("Reconciliation")
    reconciliation.append(
        [
            "Measure",
            "Programme",
            "Source reported",
            "Recalculated",
            "Difference",
            "Status",
            "Source evidence",
            "Decision history",
        ]
    )
    for measure in report.get("measures", []):
        reconciliation.append(
            [
                _cell_text(measure.get("measure")),
                _cell_text(measure.get("programme")),
                _cell_text(measure.get("source_a")),
                _cell_text(measure.get("source_b")),
                _cell_text(measure.get("difference")),
                _cell_text(measure.get("status")),
                _cell_text(measure.get("source_evidence")),
                _cell_text(measure.get("decisions")),
            ]
        )

    exceptions = workbook.create_sheet("Accepted exceptions")
    exceptions.append(
        ["Finding", "Discrepancy", "Rule", "Rationale", "Data Owner decision", "Status"]
    )
    for finding in report.get("findings", []):
        exception = finding.get("exception") or {}
        if exception.get("status") == "accepted":
            exceptions.append(
                [
                    _cell_text(finding.get("id")),
                    _cell_text(finding.get("discrepancy_id")),
                    _cell_text(finding.get("rule_id")),
                    _cell_text(exception.get("rationale")),
                    _cell_text(exception.get("decision_rationale")),
                    _cell_text(exception.get("status")),
                ]
            )
    if exceptions.max_row == 1:
        exceptions.append(["No accepted exceptions are recorded for this run."])

    records = workbook.create_sheet("Canonical records")
    record_fields = [
        "indicator_id",
        "indicator_name",
        "programme",
        "financial_year",
        "reporting_period",
        "annual_target",
        "period_target",
        "period_actual",
        "cumulative_actual",
        "baseline_value",
        "reported_variance",
        "calculated_variance",
        "reported_achievement_percentage",
        "calculated_achievement_percentage",
        "reported_status",
        "calculation_state",
        "validation_status",
        "worksheet_name",
        "source_row_number",
        "data_origin",
    ]
    records.append(record_fields)
    for record in report.get("records", []):
        records.append([_cell_text(record.get(field)) for field in record_fields])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        if sheet.max_column:
            sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4A235A")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        for column in range(1, sheet.max_column + 1):
            values = [
                len(str(sheet.cell(row, column).value or ""))
                for row in range(1, min(sheet.max_row, 80) + 1)
            ]
            sheet.column_dimensions[get_column_letter(column)].width = min(
                max(max(values, default=10) + 2, 12), 48
            )
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _pdf_escape(text: str) -> bytes:
    safe = text.encode("cp1252", errors="replace").decode("cp1252")
    escaped = safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return escaped.encode("cp1252")


def _pdf_document(pages: list[list[str]]) -> bytes:
    objects: list[bytes] = [b"", b""]
    font_id = 3
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    page_ids: list[int] = []
    for page_lines in pages:
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        drawing = [b"BT", b"/F1 10 Tf", b"48 750 Td", b"14 TL"]
        for index, line in enumerate(page_lines):
            if index:
                drawing.append(b"T*")
            drawing.append(b"(" + _pdf_escape(line) + b") Tj")
        drawing.append(b"ET")
        stream = b"\n".join(drawing)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
    kids = " ".join(f"{object_id} 0 R" for object_id in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for object_id, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{object_id} 0 obj\n".encode())
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF"
    )
    output.extend(trailer.encode())
    return bytes(output)


def build_pdf_report(report: dict[str, Any]) -> bytes:
    summary = report["summary"]
    metadata = report["metadata"]
    lines = [
        "CHIETA DATA LAB | APP VALIDATION AND RECONCILIATION",
        "",
    ]
    if summary.get("data_origin") == "SYNTHETIC":
        lines.extend(["SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY", ""])
    lines.extend(
        [
            f"Dataset: {metadata.get('dataset_name')}",
            f"Financial year: {metadata.get('financial_year')} | "
            f"Period: {metadata.get('reporting_period')}",
            f"Dataset version: {metadata.get('dataset_version')} | "
            f"SHA-256: {metadata.get('source_sha256')}",
            f"Mapping: {metadata.get('mapping_template')}",
            f"Rule set: {metadata.get('rule_set_name')} v{metadata.get('rule_set_version')}",
            f"Completed: {metadata.get('completed_at')}",
            "",
            f"Readiness: {summary.get('readiness')}",
            f"Indicators: {summary.get('indicator_count')} | "
            f"Programmes: {summary.get('programme_count')} | "
            f"Findings: {summary.get('finding_count')}",
            f"Critical: {summary.get('findings_by_severity', {}).get('CRITICAL', 0)} | "
            f"Warnings: {summary.get('findings_by_severity', {}).get('WARNING', 0)} | "
            f"Info: {summary.get('findings_by_severity', {}).get('INFO', 0)}",
            f"Rules passed: {summary.get('rules_passed')} of {summary.get('rules_total')}",
            "",
            "VALIDATION FINDINGS",
        ]
    )
    lines.extend(["", "FINDINGS BY QUALITY DIMENSION"])
    dimension_counts: dict[str, int] = {}
    for finding in report.get("findings", []):
        dimension = str(finding.get("dimension") or "Unspecified")
        dimension_counts[dimension] = dimension_counts.get(dimension, 0) + 1
    if dimension_counts:
        lines.extend(f"{name}: {count}" for name, count in sorted(dimension_counts.items()))
    else:
        lines.append("No findings were recorded.")
    lines.extend(["", "DEPENDENCIES"])
    for dependency in metadata.get("dependencies", summary.get("dependencies", [])):
        lines.append(f"{dependency.get('name')}: {dependency.get('status')}")
    readiness_reasons = metadata.get("readiness_reasons", summary.get("readiness_reasons", []))
    if readiness_reasons:
        lines.append("Readiness reasons:")
        lines.extend(f"- {reason}" for reason in readiness_reasons)
    for finding in report.get("findings", []):
        prefix = (
            f"[{finding.get('discrepancy_id')} / {finding.get('rule_id')} / "
            f"{finding.get('severity')}] "
        )
        detail = (
            f"{finding.get('description')} | Programme: {finding.get('programme') or '—'} | "
            f"Indicator: {finding.get('indicator_id') or '—'} | Status: {finding.get('status')}"
        )
        lines.extend(wrap(prefix + detail, width=95) or [prefix + detail])
        for evidence in finding.get("evidence", []):
            source = (
                f"  Source: {evidence.get('worksheet_name') or evidence.get('filename') or '—'} "
                f"{evidence.get('cell_address') or evidence.get('paragraph_reference') or ''}; "
                f"value={evidence.get('original_value') or evidence.get('original_text') or '—'}"
            )
            lines.extend(wrap(source, width=95) or [source])
        lines.append("")
    lines.append("RECONCILIATION MEASURES")
    for measure in report.get("measures", []):
        text = (
            f"{measure.get('measure')} | {measure.get('programme') or '—'} | "
            f"Source: {measure.get('source_a')} | Recalculated: {measure.get('source_b')} | "
            f"Difference: {measure.get('difference')} | {measure.get('status')}"
        )
        lines.extend(wrap(text, width=95) or [text])
        for decision in measure.get("decisions", []):
            lines.extend(
                wrap(
                    f"  Data Owner decision: {decision.get('decision')} — "
                    f"{decision.get('rationale')}",
                    width=95,
                )
            )
    lines.extend(["", "ACCEPTED EXCEPTIONS"])
    for finding in report.get("findings", []):
        exception = finding.get("exception")
        if exception and exception.get("status") == "accepted":
            lines.extend(
                wrap(
                    f"{finding.get('discrepancy_id')} / {finding.get('rule_id')}: "
                    f"{exception.get('rationale')} "
                    f"Decision: {exception.get('decision_rationale') or '—'}",
                    width=95,
                )
            )
    if not any(
        finding.get("exception", {}).get("status") == "accepted"
        for finding in report.get("findings", [])
    ):
        lines.append("No accepted exceptions are recorded for this run.")
    pages = [lines[index : index + 50] for index in range(0, len(lines), 50)] or [[]]
    return _pdf_document(pages)
