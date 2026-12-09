from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine, inspect

from app.db.base import Base
from app.models import (  # noqa: F401
    AppIngestionRun,
    AppValidationRule,
    AppValidationRuleSet,
    AppValidationRun,
)
from app.modules.performance.engine import evaluate, parse_narrative, parse_workbook
from app.modules.performance.engine.calculations import calculate
from app.modules.performance.engine.validation import BASELINE_RULES
from app.modules.performance.schemas import ValidationRuleSetVersionInput
from app.modules.performance.services.app_ingestion_service import mapping_configuration
from app.scripts import generate_synthetic_app as generator


def _generate(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "synthetic"
    monkeypatch.setattr(generator, "DATA_ROOT", root)
    monkeypatch.setattr(generator, "APP_DIR", root / "app")
    monkeypatch.setattr(generator, "NARRATIVE_DIR", root / "narratives")
    monkeypatch.setattr(generator, "REFERENCE_DIR", root / "reference")
    monkeypatch.setattr(generator, "VALIDATION_DIR", root / "validation")
    generator.generate(indicator_count=58, seed=20261203)
    return root


def _register_ids(path: Path) -> set[str]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook["Indicator Register"]
    values = {str(row[0]) for row in sheet.iter_rows(min_row=2, values_only=True)}
    workbook.close()
    return values


def test_saved_column_mapping_extracts_values_when_source_headers_change(tmp_path: Path) -> None:
    path = tmp_path / "changed-headers.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Programme 1"
    sheet.append(["FY 2026/27 APP Report", None, None, None, None])
    sheet.append(["Source A", "Source B", "Source C", "Source D", "Source E"])
    sheet.append(["SYN-001", "Training completions", 100, 25, 23])
    workbook.save(path)
    workbook.close()

    parsed = parse_workbook(
        path,
        {
            "required_fields": ["indicator_id", "indicator_name", "annual_target"],
            "worksheets": {
                "selected_sheets": ["Programme 1"],
                "programme_sheets": ["Programme 1"],
            },
            "sheet_mappings": {
                "Programme 1": {
                    "header_row": 2,
                    "columns": {
                        1: "indicator_id",
                        2: "indicator_name",
                        3: "annual_target",
                        4: "q2_target",
                        5: "q2_actual",
                    },
                }
            },
        },
    )

    record = parsed["records"][0]
    assert (record["indicator_id"], record["annual_target"]) == ("SYN-001", 100)
    assert (record["q2_target"], record["q2_actual"]) == (25, 23)
    assert record["source"]["cells"]["q2_actual"]["cell_address"] == "E3"


def test_synthetic_app_clean_discrepant_and_corrected_source_runs(
    tmp_path: Path, monkeypatch
) -> None:
    root = _generate(tmp_path, monkeypatch)
    expected_indicators = _register_ids(root / "app" / "synthetic_indicator_register.xlsx")

    discrepancy_path = root / "app" / "synthetic_app_2026_27_q2.xlsx"
    narrative_path = root / "narratives" / "synthetic_q2_performance_narrative.docx"
    workbook = parse_workbook(discrepancy_path)
    narrative = parse_narrative(narrative_path)
    results = evaluate(
        workbook,
        narrative,
        reference_indicators=expected_indicators,
        context={"financial_year": "2026/27", "reporting_period": "Q2"},
    )

    assert len(workbook["records"]) == len(expected_indicators) == 58
    assert workbook["metadata"]["data_origin"] == "SYNTHETIC"
    assert workbook["metadata"]["sha256"]
    assert len(results["rule_results"]) == 8
    assert {finding["discrepancy_id"] for finding in results["findings"]} == {
        f"D-{number:02}" for number in range(1, 13)
    }
    rule_status = {item["rule_id"]: item["status"] for item in results["rule_results"]}
    assert rule_status["R-06"] == "passed"
    assert rule_status["R-07"] == "not_applicable"

    missing_results = evaluate(
        parse_workbook(root / "validation" / "synthetic_app_missing_indicators.xlsx"),
        reference_indicators=expected_indicators,
        context={"financial_year": "2026/27", "reporting_period": "Q2"},
    )
    assert {item["rule_id"] for item in missing_results["findings"]} >= {"R-06"}
    assert (
        next(item for item in missing_results["rule_results"] if item["rule_id"] == "R-06")[
            "status"
        ]
        == "failed"
    )
    first = next(row for row in workbook["records"] if row["indicator_id"] == "IND-001")
    assert first["source"]["cells"]["annual_target"]["cell_address"] == "G2"
    assert first["source"]["cells"]["annual_target"]["worksheet_name"].startswith("Programme 1")
    assert any(evidence["cell_address"] == "C2" for evidence in workbook["evidence"])

    clean_path = root / "validation" / "synthetic_app_clean.xlsx"
    clean_narrative_path = root / "validation" / "synthetic_app_clean_q2_narrative.docx"
    clean_results = evaluate(
        parse_workbook(clean_path),
        parse_narrative(clean_narrative_path),
        reference_indicators=expected_indicators,
        context={"financial_year": "2026/27", "reporting_period": "Q2"},
    )
    assert clean_results["findings"] == []
    assert clean_results["summary"]["readiness"] == "READY"
    clean_measure_names = {measure["measure"] for measure in clean_results["measures"]}
    assert {"narrative_ahead_count", "narrative_indicator_status"} <= clean_measure_names

    corrected_path = tmp_path / "corrected_app.xlsx"
    shutil.copyfile(discrepancy_path, corrected_path)
    corrected = load_workbook(corrected_path)
    source = load_workbook(clean_path, data_only=True)
    summary = corrected["Dashboard Summary"]
    clean_summary = source["Dashboard Summary"]
    for row_number in range(2, 6):
        for column in (2, 3, 4):
            summary.cell(row_number, column).value = clean_summary.cell(row_number, column).value
    for sheet_name in source.sheetnames:
        if not sheet_name.startswith("Programme"):
            continue
        target_sheet = corrected[sheet_name]
        clean_sheet = source[sheet_name]
        columns = {str(cell.value): cell.column for cell in target_sheet[1]}
        for row_number in range(2, target_sheet.max_row + 1):
            if target_sheet.cell(row_number, columns["Formula Audit"]).data_type == "e":
                target_sheet.cell(row_number, columns["Formula Audit"]).value = None
        target_sheet.cell(2, columns["Annual Target"]).value = clean_sheet.cell(
            2, columns["Annual Target"]
        ).value
        target_sheet.cell(2, columns["Reported Cumulative Actual"]).value = clean_sheet.cell(
            2, columns["Reported Cumulative Actual"]
        ).value
    corrected.save(corrected_path)
    corrected.close()
    source.close()

    corrected_results = evaluate(
        parse_workbook(corrected_path),
        parse_narrative(clean_narrative_path),
        reference_indicators=expected_indicators,
        context={"financial_year": "2026/27", "reporting_period": "Q2"},
    )
    assert corrected_results["findings"] == []
    assert corrected_results["summary"]["readiness"] == "READY"
    assert (
        corrected_results["records"][0]["source"]["cells"]["annual_target"]["original_value"]
        != "not-a-number"
    )


def test_decimal_calculations_preserve_missing_and_zero_denominator_states() -> None:
    valid = calculate("sum", {"period_actual": "2.5", "period_target": "4", "annual_target": "8"})
    missing = calculate("sum", {"period_actual": "2.5", "period_target": None})
    zero = calculate("sum", {"period_actual": "2.5", "period_target": "0"})

    assert valid["calculated_variance"] == "-1.5"
    assert valid["calculated_achievement_percentage"] == "62.5"
    assert missing["state"] == "missing"
    assert missing["calculated_variance"] is None
    assert zero["state"] == "zero_denominator"
    assert zero["calculated_achievement_percentage"] is None


def test_q2_dashboard_workbook_headers_are_parsed_without_reshaping(tmp_path: Path) -> None:
    path = tmp_path / "performance_dashboard_q2.xlsx"
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Dashboard"
    summary.cell(1, 1, "CHIETA STRATEGIC PROGRAMMES BASELINE PERFORMANCE DASHBOARD")
    summary.cell(5, 1, "PROGRAMME NUMBER")
    detail = workbook.create_sheet("2")
    detail.cell(2, 1, "PROGRAMME 2: RESEARCH AND SKILLS PLANNING")
    headers = [
        "Performance Indicator",
        None,
        "2026/27",
        "Six Monthly Target",
        "Six Monthly Actual",
        "Q2 Target",
        "Q2 Actual",
    ]
    for column, value in enumerate(headers, 1):
        detail.cell(4, column, value)
    detail.cell(5, 3, "Target")
    values = ["2.1", "Track and Trace learners in the sector", 10, 4, 3, 2, 1]
    for column, value in enumerate(values, 1):
        detail.cell(6, column, value)
    workbook.save(path)
    workbook.close()

    configuration = {
        "aliases": {"indicator_name": ["Column 2"]},
        "required_fields": ["indicator_id", "indicator_name", "annual_target"],
        "worksheets": {
            "selected_sheets": ["Dashboard", "2"],
            "summary_sheets": ["Dashboard"],
            "programme_sheets": ["2"],
        },
    }
    parsed = parse_workbook(path, configuration)

    assert len(parsed["records"]) == 1
    record = parsed["records"][0]
    assert record["indicator_id"] == "2.1"
    assert record["indicator_name"] == "Track and Trace learners in the sector"
    assert record["annual_target"] == 10
    assert record["q2_target"] == 2
    assert record["q2_actual"] == 1
    assert record["programme"] == "RESEARCH AND SKILLS PLANNING"
    assert record["source"]["cells"]["q2_actual"]["cell_address"] == "G6"


def test_mapping_configuration_routes_wide_period_aliases_to_their_own_quarters() -> None:
    fields = [
        SimpleNamespace(
            canonical_field="period_target",
            aliases=["target", "Q1 Target", "Q2 Target"],
            required=True,
        ),
        SimpleNamespace(
            canonical_field="period_actual",
            aliases=["actual", "Q1 Actual", "Q2 Actual"],
            required=True,
        ),
    ]
    config = mapping_configuration(fields, ["Dashboard", "2"], "Q2")

    assert "Q1 Target" in config["aliases"]["q1_target"]
    assert "Q2 Target" in config["aliases"]["q2_target"]
    assert "Q1 Actual" in config["aliases"]["q1_actual"]
    assert "Q2 Actual" in config["aliases"]["q2_actual"]


def test_rule_configuration_controls_severity_blocking_tolerance_and_enablement(
    tmp_path: Path, monkeypatch
) -> None:
    root = _generate(tmp_path, monkeypatch)
    configured = [{**rule} for rule in BASELINE_RULES]
    next(rule for rule in configured if rule["id"] == "R-01")["enabled"] = False
    next(rule for rule in configured if rule["id"] == "R-04")["tolerance"] = "1000000"

    results = evaluate(
        parse_workbook(root / "app" / "synthetic_app_2026_27_q2.xlsx"),
        parse_narrative(root / "narratives" / "synthetic_q2_performance_narrative.docx"),
        rules=configured,
        context={"financial_year": "2026/27", "reporting_period": "Q2"},
    )

    statuses = {result["rule_id"]: result["status"] for result in results["rule_results"]}
    assert statuses["R-01"] == "disabled"
    assert statuses["R-04"] == "passed"
    assert not any(finding["discrepancy_id"] == "D-10" for finding in results["findings"])
    assert results["summary"]["rules_disabled"] == 1


def test_rule_set_versions_require_a_complete_catalogue_and_preserve_fundamental_rules() -> None:
    rules = [
        {
            "rule_id": rule["id"],
            "name": rule["id"],
            "description": f"Rule {rule['id']} test configuration.",
            "enabled": True,
            "severity": rule["severity"],
            "dimension": rule["dimension"],
            "tolerance": "0",
            "publication_blocking": rule["publication_blocking"],
        }
        for rule in BASELINE_RULES
    ]
    valid = ValidationRuleSetVersionInput(
        name="APP-QPR test version",
        description="Synthetic configuration test.",
        rules=rules,
    )
    assert len(valid.rules) == 8

    rules[0]["enabled"] = False
    with pytest.raises(ValueError, match="R-01 must remain enabled"):
        ValidationRuleSetVersionInput(
            name="APP-QPR invalid version",
            description="Synthetic invalid configuration.",
            rules=rules,
        )


def test_performance_models_create_the_declared_database_schema() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    tables = set(inspect(engine).get_table_names())

    assert {
        "app_ingestion_runs",
        "app_performance_records",
        "app_source_evidence",
        "validation_runs",
        "validation_findings",
        "validation_finding_evidence",
        "validation_rule_results",
        "validation_rule_sets",
        "validation_rules",
        "validation_finding_comments",
        "validation_finding_history",
        "validation_exceptions",
        "reconciliation_measures",
        "reconciliation_comments",
        "reconciliation_decisions",
    } <= tables
