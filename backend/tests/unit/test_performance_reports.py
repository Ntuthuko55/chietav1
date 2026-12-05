from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from app.modules.performance.services.readiness_service import assess_readiness
from app.modules.performance.services.report_exports import build_excel_report, build_pdf_report


def _report() -> dict[str, object]:
    return {
        "summary": {
            "data_origin": "SYNTHETIC",
            "readiness": "REVIEW_REQUIRED",
            "indicator_count": 1,
            "programme_count": 1,
            "finding_count": 1,
            "findings_by_severity": {"CRITICAL": 0, "WARNING": 1, "INFO": 0},
            "rules_passed": 7,
            "rules_total": 8,
            "dependencies": [
                {"name": "Performance narrative", "required": True, "status": "missing"}
            ],
        },
        "metadata": {
            "dataset_name": "Synthetic APP",
            "financial_year": "2026/27",
            "reporting_period": "Q2",
            "dataset_version": 1,
            "source_sha256": "a" * 64,
            "mapping_template": "Synthetic APP v1",
            "rule_set_name": "APP-QPR",
            "rule_set_version": 1,
            "completed_at": "2026-12-05T10:00:00+00:00",
            "readiness_reasons": [{"code": "MISSING_DEPENDENCY", "dependency": "Narrative"}],
            "dependencies": [
                {
                    "name": "APP workbook",
                    "required": True,
                    "status": "available",
                    "dataset_version": 1,
                    "filename": "synthetic.xlsx",
                    "sha256": "a" * 64,
                },
                {"name": "Performance narrative", "required": True, "status": "missing"},
            ],
        },
        "findings": [
            {
                "id": "finding-1",
                "discrepancy_id": "D-04",
                "rule_id": "R-02",
                "severity": "WARNING",
                "dimension": "validity",
                "description": '=HYPERLINK("https://example.invalid","bad")',
                "status": "EXCEPTION_ACCEPTED",
                "programme": "Programme 1",
                "indicator_id": "IND-001",
                "recommended_action": "Review the source cell.",
                "evidence": [
                    {
                        "worksheet_name": "Programme 1",
                        "cell_address": "G2",
                        "original_value": "bad",
                    }
                ],
                "exception": {
                    "status": "accepted",
                    "rationale": "Approved development demonstration exception.",
                    "decision_rationale": "Accepted for synthetic testing.",
                },
            }
        ],
        "measures": [
            {
                "measure": "indicator_count",
                "programme": "Programme 1",
                "source_a": "1",
                "source_b": "1",
                "difference": "0",
                "status": "matched",
                "source_evidence": {"worksheet_name": "Dashboard Summary", "cell_address": "B2"},
                "decisions": [
                    {
                        "decision": "accept_source_a",
                        "rationale": "Workbook summary confirmed.",
                    }
                ],
            }
        ],
        "records": [],
    }


def test_readiness_reports_findings_dependencies_and_accepted_exceptions() -> None:
    clean_dependencies = [{"name": "Narrative", "required": True, "status": "available"}]
    assert assess_readiness([], clean_dependencies)["readiness"] == "READY"
    assert (
        assess_readiness([], [{"name": "Narrative", "required": True, "status": "missing"}])[
            "readiness"
        ]
        == "REVIEW_REQUIRED"
    )
    assert (
        assess_readiness(
            [{"status": "OPEN", "severity": "CRITICAL", "publication_blocking": True}],
            clean_dependencies,
        )["readiness"]
        == "BLOCKED"
    )
    assert (
        assess_readiness(
            [{"status": "EXCEPTION_ACCEPTED", "severity": "WARNING"}], clean_dependencies
        )["readiness"]
        == "REVIEW_REQUIRED"
    )
    assert (
        assess_readiness([], clean_dependencies, [{"status": "unreconciled", "decision": None}])[
            "readiness"
        ]
        == "REVIEW_REQUIRED"
    )
    assert (
        assess_readiness(
            [], clean_dependencies, [{"status": "unreconciled", "decision": "accept_source_a"}]
        )["readiness"]
        == "READY"
    )


def test_excel_report_includes_dependencies_exceptions_and_safe_text() -> None:
    workbook = load_workbook(BytesIO(build_excel_report(_report())), data_only=True)

    assert {
        "Validation summary",
        "Dependencies",
        "Findings",
        "Reconciliation",
        "Accepted exceptions",
    } <= set(workbook.sheetnames)
    findings = workbook["Findings"]
    assert findings["H2"].value.startswith("'=")
    assert workbook["Accepted exceptions"]["A2"].value == "finding-1"
    assert workbook["Dependencies"]["A3"].value == "Performance narrative"
    workbook.close()


def test_pdf_report_is_valid_pdf_and_contains_synthetic_and_dependency_labels() -> None:
    content = build_pdf_report(_report())

    assert content.startswith(b"%PDF-1.4")
    assert b"SYNTHETIC DATA - DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY" in content
    assert b"Performance narrative: missing" in content
    assert b"FINDINGS BY QUALITY DIMENSION" in content
