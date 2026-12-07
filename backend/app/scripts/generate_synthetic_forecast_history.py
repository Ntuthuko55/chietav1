"""Create separate synthetic APP workbooks for a governed Phase 8 upload demo."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "data" / "synthetic" / "predictive"
FINANCIAL_YEARS = ("2025/26", "2026/27")
PROGRAMMES = (
    "Administration",
    "Research and Skills Planning",
    "Occupationally Directed Programmes",
    "Education and Training Quality Assurance",
)
HEADERS = (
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
    "Baseline",
    "Reported Variance",
    "Reported Achievement Percentage",
    "Reported Status",
)
INDICATORS = (
    ("SYN-001", "Improving completion", "sum", "learners", "improving"),
    ("SYN-002", "Declining completion", "sum", "learners", "declining"),
    ("SYN-003", "Stable completion", "sum", "learners", "stable"),
    ("SYN-004", "Irregular reporting", "sum", "learners", "irregular"),
    ("SYN-005", "Short synthetic history", "sum", "learners", "insufficient"),
    ("SYN-006", "Target exceeding completion", "sum", "learners", "exceed"),
    ("SYN-007", "Target shortfall completion", "sum", "learners", "miss"),
    ("SYN-008", "Non-additive participation rate", "percentage", "%", "percentage"),
)


def actual_for(kind: str, year_index: int, quarter: int, target: float) -> float:
    progress = year_index * 4 + quarter
    if kind == "improving":
        return round(target * (0.45 + progress * 0.025))
    if kind == "declining":
        return round(target * max(0.3, 1.12 - progress * 0.035))
    if kind == "stable":
        return round(target * 0.82)
    if kind == "irregular":
        return round(target * (0.42, 1.18, 0.62, 1.04)[(quarter - 1) % 4])
    if kind == "exceed":
        return round(target * 1.15)
    if kind == "miss":
        return round(target * 0.45)
    if kind == "percentage":
        return round(55 + ((progress * 7) % 40), 1)
    return round(target * 0.6)


def should_skip(kind: str, year_index: int, quarter: int) -> bool:
    irregular_missing = kind == "irregular" and (
        (year_index == 0 and quarter == 2) or (year_index == 1 and quarter == 3)
    )
    sparse_history = kind == "insufficient" and not (year_index == 1 and quarter == 1)
    return irregular_missing or (sparse_history)


def build_workbook(path: Path, financial_year: str, year_index: int, quarter: int) -> None:
    workbook = Workbook()
    metadata = workbook.active
    metadata.title = "Source Metadata"
    metadata.append(["data_origin", "SYNTHETIC"])
    metadata.append(["financial_year", financial_year])
    metadata.append(["reporting_period", f"Q{quarter}"])
    for programme_index, programme in enumerate(PROGRAMMES):
        short_names = ("Admin", "Research", "Occupational", "ETQA")
        sheet = workbook.create_sheet(f"P{programme_index + 1} - {short_names[programme_index]}")
        sheet.append(list(HEADERS))
        for index, (indicator_id, name, method, unit, kind) in enumerate(INDICATORS):
            if index % len(PROGRAMMES) != programme_index or should_skip(kind, year_index, quarter):
                continue
            annual_target = 100.0 if method == "percentage" else 400.0
            period_target = 25.0 if method == "percentage" else 100.0
            value = actual_for(kind, year_index, quarter, period_target)
            quarter_actuals = [None, None, None, None]
            for historical_quarter in range(1, quarter + 1):
                if not should_skip(kind, year_index, historical_quarter):
                    quarter_actuals[historical_quarter - 1] = actual_for(
                        kind, year_index, historical_quarter, period_target
                    )
            cumulative = (
                sum(period_value for period_value in quarter_actuals if period_value is not None)
                if method == "sum"
                else None
            )
            sheet.append(
                [
                    indicator_id,
                    f"SYNTHETIC — {name}",
                    f"Programme {programme_index + 1} - {programme}",
                    "Synthetic demonstration",
                    unit,
                    method,
                    annual_target,
                    period_target,
                    period_target,
                    period_target,
                    period_target,
                    *quarter_actuals,
                    cumulative,
                    0,
                    value - period_target,
                    value / period_target * 100,
                    "Synthetic",
                ]
            )
    workbook.save(path)


def generate() -> dict[str, object]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    files = []
    for year_index, financial_year in enumerate(FINANCIAL_YEARS):
        for quarter in range(1, 5):
            path = OUTPUT / f"synthetic_forecast_{financial_year.replace('/', '-')}_q{quarter}.xlsx"
            build_workbook(path, financial_year, year_index, quarter)
            files.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "financial_year": financial_year,
                    "reporting_period": f"Q{quarter}",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    manifest = {
        "dataset": "CHIETA Phase 8 forecast demo",
        "data_origin": "SYNTHETIC",
        "purpose": "Development and demonstration only",
        "calendar_note": (
            "Use only when these year and quarter codes exist in the configured local "
            "test database calendar."
        ),
        "files": files,
        "indicators": [item[0] for item in INDICATORS],
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (OUTPUT / "README.md").write_text(
        "# Synthetic forecast source files\n\n"
        "These eight XLSX workbooks contain generated demonstration data only. Their "
        "`Source Metadata` sheet labels each workbook `SYNTHETIC` and names the "
        "financial year and quarter. Upload each workbook through the existing "
        "catalogue and approved APP ingestion workflow; do not import these rows "
        "directly into operational tables. Configure the same financial years and "
        "reporting period codes in an isolated development database first. The "
        "synthetic indicators exercise improving, declining, stable, irregular, "
        "sparse, above-target, below-target and non-additive histories.\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(generate(), indent=2))
