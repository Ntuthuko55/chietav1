"""Generate reproducible, file-backed APP examples for development and testing."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "data" / "synthetic"
APP_DIR = DATA_ROOT / "app"
NARRATIVE_DIR = DATA_ROOT / "narratives"
REFERENCE_DIR = DATA_ROOT / "reference"
VALIDATION_DIR = DATA_ROOT / "validation"

PROGRAMMES = (
    (1, "Administration"),
    (2, "Research and Skills Planning"),
    (3, "Occupationally Directed Programmes"),
    (4, "Education and Training Quality Assurance"),
)
HEADERS = [
    "Indicator ID",
    "Indicator Name",
    "Programme",
    "Category",
    "Unit",
    "Calculation Method",
    "Annual Target",
    "Q1 Target",
    "Q2 Target",
    "Q3 Target",
    "Q4 Target",
    "Q1 Actual",
    "Q2 Actual",
    "Q3 Actual",
    "Q4 Actual",
    "Cumulative Actual",
    "Reported Cumulative Actual",
    "Baseline",
    "Reported Variance",
    "Reported Achievement Percentage",
    "Reported Status",
    "Formula Audit",
]


def _docx(path: Path, paragraphs: list[str]) -> None:
    """Write a minimal standards-compliant DOCX using only Python's standard library."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        '<w:p><w:r><w:t xml:space="preserve">' + escape(text) + "</w:t></w:r></w:p>"
        for text in paragraphs
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.'
        'document.main+xml"/>'
        "</Types>"
    )
    relationships = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", document)


def _program_for(index: int, count: int) -> tuple[int, str]:
    programme_number = min(
        4,
        ((index - 1) * 4 // count) + 1,
    )
    name = dict(PROGRAMMES)[programme_number]
    return programme_number, name


def _status(actual: int, target: int) -> str:
    if actual > target:
        return "Ahead"
    if actual == target:
        return "On Track"
    if target and actual * 5 >= target * 4:
        return "At Risk"
    return "Behind"


def _build_records(count: int, seed: int, quarter: int) -> list[dict[str, object]]:
    rng = random.Random(seed)
    records: list[dict[str, object]] = []
    for index in range(1, count + 1):
        programme_number, programme_name = _program_for(index, count)
        annual_target = rng.randint(40, 180)
        q_targets = [max(1, round(annual_target / 4)) for _ in range(4)]
        q_actuals: list[int | None] = []
        for q in range(1, 5):
            q_actuals.append(rng.randint(0, q_targets[q - 1] + 8) if q <= quarter else None)
        cumulative = sum(value or 0 for value in q_actuals[:quarter])
        period_actual = q_actuals[quarter - 1] or 0
        baseline = rng.randint(0, 25)
        records.append(
            {
                "indicator_id": f"IND-{index:03}",
                "indicator_name": f"Synthetic indicator {index:03}",
                "programme_number": programme_number,
                "programme": f"Programme {programme_number} - {programme_name}",
                "category": f"Synthetic category {((index - 1) % 3) + 1}",
                "unit": "count",
                "calculation_method": "sum",
                "annual_target": annual_target,
                "q_targets": q_targets,
                "q_actuals": q_actuals,
                "cumulative_actual": cumulative,
                "reported_cumulative_actual": cumulative,
                "baseline": baseline,
                "reported_variance": period_actual - q_targets[quarter - 1],
                "reported_achievement_percentage": round(
                    period_actual / q_targets[quarter - 1] * 100, 2
                ),
                "reported_status": _status(period_actual, q_targets[quarter - 1]),
                "formula_audit": None,
            }
        )
    return records


def _write_workbook(
    path: Path, records: list[dict[str, object]], quarter: int, *, metadata_period: str, clean: bool
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Dashboard Summary"
    summary.append(
        ["Programme", "Indicator Count", "Baseline Total", "Cumulative Actual Total", "Ahead Count"]
    )
    grouped: dict[str, list[dict[str, object]]] = {}
    for record in records:
        grouped.setdefault(str(record["programme"]), []).append(record)
    for programme, rows in grouped.items():
        summary.append(
            [
                programme,
                len(rows),
                sum(int(row["baseline"]) for row in rows),
                sum(int(row["reported_cumulative_actual"]) for row in rows),
                sum(row["reported_status"] == "Ahead" for row in rows),
            ]
        )

    for number, name in PROGRAMMES:
        programme = f"Programme {number} - {name}"
        rows = grouped.get(programme, [])
        if not rows:
            continue
        sheet = workbook.create_sheet(programme[:31])
        sheet.append(HEADERS)
        for row in rows:
            values = [
                row["indicator_id"],
                row["indicator_name"],
                row["programme"],
                row["category"],
                row["unit"],
                row["calculation_method"],
                row["annual_target"],
                *row["q_targets"],
                *row["q_actuals"],
                row["cumulative_actual"],
                row["reported_cumulative_actual"],
                row["baseline"],
                row["reported_variance"],
                row["reported_achievement_percentage"],
                row["reported_status"],
                row["formula_audit"],
            ]
            sheet.append(values)
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

    metadata = workbook.create_sheet("Source Metadata")
    metadata.sheet_state = "hidden"
    for key, value in (
        ("data_origin", "SYNTHETIC"),
        ("financial_year", "2026/27"),
        ("reporting_period", metadata_period),
    ):
        metadata.append([key, value])

    for sheet in workbook.worksheets:
        if sheet.title == "Source Metadata":
            continue
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4A235A")
    workbook.save(path)


def _make_narrative(
    path: Path,
    records: list[dict[str, object]],
    quarter: int,
    *,
    discrepancies: bool,
    financial_year: str = "2026/27",
) -> None:
    ahead_count = sum(row["reported_status"] == "Ahead" for row in records)
    paragraphs = [
        "DATA ORIGIN: SYNTHETIC — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY",
        f"APP performance report FY {financial_year}, Q{quarter}.",
        f"The report covers {len(records)} indicators and {len(records)} targets.",
        f"{ahead_count + (2 if discrepancies else 0)} indicators ahead of schedule.",
        "Status definition: Ahead means actual exceeds the period target; "
        "On Track means actual equals target.",
    ]
    if discrepancies:
        paragraphs.append(
            "Status definition: Behind means actual is below the period target; "
            "At Risk means actual is near target."
        )
    for row in records:
        status = str(row["reported_status"])
        if discrepancies and row["indicator_id"] == "IND-001":
            status = "Behind" if status != "Behind" else "Ahead"
        paragraphs.append(f"{row['indicator_id']} status: {status}.")
    _docx(path, paragraphs)


def _write_reference_files(count: int, seed: int) -> None:
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    with (REFERENCE_DIR / "synthetic_programmes.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(["programme_number", "programme_name", "data_origin"])
        writer.writerows([[number, name, "SYNTHETIC"] for number, name in PROGRAMMES])
    with (REFERENCE_DIR / "synthetic_reporting_periods.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(["financial_year", "reporting_period", "quarter_number", "data_origin"])
        writer.writerows(
            [["2026/27", f"Q{quarter}", quarter, "SYNTHETIC"] for quarter in range(1, 5)]
        )
    with (REFERENCE_DIR / "synthetic_financial_years.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(["financial_year", "start_date", "end_date", "data_origin"])
        writer.writerow(["2025/26", "2025-04-01", "2026-03-31", "SYNTHETIC"])
        writer.writerow(["2026/27", "2026-04-01", "2027-03-31", "SYNTHETIC"])
    template = {
        "template_code": "APP-QPR-SYNTHETIC",
        "version": 1,
        "data_origin": "SYNTHETIC",
        "worksheets": {
            "summary_sheets": ["Dashboard Summary"],
            "programme_sheets": [f"Programme {number} - {name}" for number, name in PROGRAMMES],
        },
        "required_fields": ["indicator_id", "indicator_name", "annual_target"],
        "optional_fields": [
            field
            for field in (
                "programme",
                "category",
                "unit",
                "calculation_method",
                "q1_target",
                "q2_target",
                "q3_target",
                "q4_target",
                "q1_actual",
                "q2_actual",
                "q3_actual",
                "q4_actual",
                "cumulative_actual",
                "reported_cumulative_actual",
                "baseline_value",
                "reported_variance",
                "reported_achievement_percentage",
                "reported_status",
            )
        ],
        "missing_value_policy": "preserve_as_null",
        "formula_policy": "never_execute; retain_formula_and_cached_value_separately",
        "indicator_row_detection": {"field": "indicator_id", "nonempty": True},
        "generator": {"default_indicator_count": count, "seed": seed},
    }
    (REFERENCE_DIR / "app_qpr_mapping_template_v1.json").write_text(
        json.dumps(template, indent=2), encoding="utf-8"
    )


def _write_register(records: list[dict[str, object]]) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Indicator Register"
    sheet.append(
        [
            "Indicator ID",
            "Indicator Name",
            "Programme",
            "Category",
            "Unit",
            "Calculation Method",
            "Data Origin",
        ]
    )
    for row in records:
        sheet.append(
            [
                row["indicator_id"],
                row["indicator_name"],
                row["programme"],
                row["category"],
                row["unit"],
                row["calculation_method"],
                "SYNTHETIC",
            ]
        )
    workbook.save(APP_DIR / "synthetic_indicator_register.xlsx")
    targets = Workbook()
    target_sheet = targets.active
    target_sheet.title = "Quarterly Targets"
    target_sheet.append(
        [
            "Indicator ID",
            "Financial Year",
            "Q1 Target",
            "Q2 Target",
            "Q3 Target",
            "Q4 Target",
            "Data Origin",
        ]
    )
    for row in records:
        target_sheet.append([row["indicator_id"], "2026/27", *row["q_targets"], "SYNTHETIC"])
    targets.save(APP_DIR / "synthetic_quarterly_targets.xlsx")
    dictionary = Workbook()
    fields = dictionary.active
    fields.title = "Fields"
    fields.append(["Field", "Meaning", "Type", "Data Origin"])
    for header in HEADERS:
        fields.append([header, f"Synthetic APP field: {header}", "Source value", "SYNTHETIC"])
    dictionary.save(REFERENCE_DIR / "synthetic_data_dictionary.xlsx")


def _make_variants(source: Path) -> None:
    workbook = load_workbook(source)
    programme_sheets = [
        sheet for sheet in workbook.worksheets if sheet.title.startswith("Programme")
    ]
    programme_sheet = programme_sheets[0]
    columns = {str(cell.value): cell.column for cell in programme_sheet[1]}
    # A real Excel error cell is written in the source file and parsed as an error value.
    for sheet, error in zip(programme_sheets[:3], ("#REF!", "#DIV/0!", "#VALUE!"), strict=False):
        sheet_columns = {str(cell.value): cell.column for cell in sheet[1]}
        cell = sheet.cell(2, sheet_columns["Formula Audit"])
        cell.value = error
        cell.data_type = "e"
    programme_sheet.cell(2, columns["Annual Target"]).value = "not-a-number"
    summary = workbook["Dashboard Summary"]
    summary.cell(2, 3).value = (summary.cell(2, 3).value or 0) + 17
    summary.cell(2, 4).value = (summary.cell(2, 4).value or 0) + 19
    summary.cell(2, 2).value = max(0, (summary.cell(2, 2).value or 1) - 1)
    q1_column = columns["Q1 Actual"]
    q2_column = columns["Q2 Actual"]
    cumulative_column = columns["Reported Cumulative Actual"]
    q1_actual = int(programme_sheet.cell(2, q1_column).value or 0)
    q2_actual = int(programme_sheet.cell(2, q2_column).value or 0)
    programme_sheet.cell(2, cumulative_column).value = q1_actual + q2_actual + 5
    workbook.save(VALIDATION_DIR / "synthetic_app_q2_discrepancies.xlsx")
    workbook.close()

    invalid = load_workbook(source)
    invalid_sheet = next(
        sheet for sheet in invalid.worksheets if sheet.title.startswith("Programme 1")
    )
    invalid_cols = {str(cell.value): cell.column for cell in invalid_sheet[1]}
    invalid_sheet.cell(2, invalid_cols["Annual Target"]).value = "invalid numeric text"
    invalid.save(VALIDATION_DIR / "synthetic_app_invalid_values.xlsx")
    invalid.close()

    duplicates = load_workbook(source)
    duplicate_sheet = next(
        sheet for sheet in duplicates.worksheets if sheet.title.startswith("Programme 1")
    )
    if duplicate_sheet.max_row < 3:
        duplicate_sheet.append([cell.value for cell in duplicate_sheet[2]])
    else:
        duplicate_sheet.cell(3, 1).value = duplicate_sheet.cell(2, 1).value
    duplicates.save(VALIDATION_DIR / "synthetic_app_duplicate_indicators.xlsx")
    duplicates.close()

    missing = load_workbook(source)
    missing_sheet = next(
        sheet for sheet in missing.worksheets if sheet.title.startswith("Programme 1")
    )
    missing_sheet.delete_rows(2, 1)
    missing.save(VALIDATION_DIR / "synthetic_app_missing_indicators.xlsx")
    missing.close()

    drift = load_workbook(source)
    drift_sheet = next(sheet for sheet in drift.worksheets if sheet.title.startswith("Programme 1"))
    drift_sheet.cell(1, 7).value = "Unrecognised target label"
    drift.save(VALIDATION_DIR / "synthetic_app_layout_changes.xlsx")
    drift.close()


def generate(indicator_count: int = 58, seed: int = 20261203) -> dict[str, object]:
    if indicator_count < 4:
        raise ValueError(
            "At least four indicators are needed to produce all controlled discrepancy examples."
        )
    for directory in (APP_DIR, NARRATIVE_DIR, REFERENCE_DIR, VALIDATION_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    _write_reference_files(indicator_count, seed)
    generated_paths: list[Path] = []
    for quarter in range(1, 5):
        records = _build_records(indicator_count, seed + quarter, quarter)
        workbook_path = APP_DIR / f"synthetic_app_2026_27_q{quarter}.xlsx"
        _write_workbook(workbook_path, records, quarter, metadata_period=f"Q{quarter}", clean=True)
        narrative_path = NARRATIVE_DIR / f"synthetic_q{quarter}_performance_narrative.docx"
        _make_narrative(narrative_path, records, quarter, discrepancies=False)
        generated_paths.extend((workbook_path, narrative_path))
        if quarter == 2:
            clean_copy = VALIDATION_DIR / "synthetic_app_clean.xlsx"
            _write_workbook(clean_copy, records, quarter, metadata_period="Q2", clean=True)
            _make_narrative(
                VALIDATION_DIR / "synthetic_app_clean_q2_narrative.docx",
                records,
                quarter,
                discrepancies=False,
            )
            _make_variants(workbook_path)
            discrepancy_workbook = APP_DIR / "synthetic_app_2026_27_q2.xlsx"
            # Keep the main Q2 workbook aligned with the controlled discrepancy case.
            discrepancy_file = VALIDATION_DIR / "synthetic_app_q2_discrepancies.xlsx"
            discrepancy_file.replace(discrepancy_workbook)
            narrative_discrepancy = NARRATIVE_DIR / "synthetic_q2_performance_narrative.docx"
            _make_narrative(
                narrative_discrepancy,
                records,
                quarter,
                discrepancies=True,
                financial_year="2025/26",
            )
            generated_paths.extend((clean_copy, discrepancy_workbook, narrative_discrepancy))

    annual_records = _build_records(indicator_count, seed + 100, 4)
    annual_path = APP_DIR / "synthetic_app_2025_26.xlsx"
    _write_workbook(annual_path, annual_records, 4, metadata_period="ANNUAL", clean=True)
    _write_register(annual_records)
    generated_paths.extend(
        (
            annual_path,
            APP_DIR / "synthetic_indicator_register.xlsx",
            APP_DIR / "synthetic_quarterly_targets.xlsx",
            REFERENCE_DIR / "synthetic_data_dictionary.xlsx",
        )
    )
    files = []
    for path in sorted(p for p in DATA_ROOT.rglob("*") if p.is_file()):
        files.append(
            {
                "path": path.relative_to(DATA_ROOT).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "size_bytes": path.stat().st_size,
                "data_origin": "SYNTHETIC",
            }
        )
    manifest = {
        "manifest_version": 1,
        "generated_by": "backend.app.scripts.generate_synthetic_app",
        "indicator_count": indicator_count,
        "seed": seed,
        "data_origin": "SYNTHETIC",
        "notice": "Synthetic development and demonstration files; not CHIETA operational records.",
        "files": files,
    }
    (DATA_ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indicator-count", type=int, default=58)
    parser.add_argument("--seed", type=int, default=20261203)
    args = parser.parse_args()
    manifest = generate(args.indicator_count, args.seed)
    print(
        f"Generated {len(manifest['files'])} file-backed synthetic source files under {DATA_ROOT}"
    )
    print(f"Indicators: {manifest['indicator_count']}; seed: {manifest['seed']}")


if __name__ == "__main__":
    main()
