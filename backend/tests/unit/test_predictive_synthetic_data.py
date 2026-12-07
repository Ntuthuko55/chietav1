"""Synthetic Phase 8 workbooks use the governed APP source format and origin labels."""

from app.modules.performance.engine.workbook_parser import parse_workbook
from app.scripts.generate_synthetic_forecast_history import build_workbook, should_skip


def test_generated_workbook_is_marked_synthetic_and_has_traceable_period_metadata(tmp_path):
    path = tmp_path / "synthetic_q2.xlsx"
    build_workbook(path, "2026/27", year_index=1, quarter=2)
    parsed = parse_workbook(path)

    assert parsed["metadata"]["data_origin"] == "SYNTHETIC"
    assert parsed["metadata"]["financial_year"] == "2026/27"
    assert parsed["metadata"]["reporting_period"] == "Q2"
    assert any(row["indicator_id"] == "SYN-001" for row in parsed["records"])
    assert all(row["indicator_name"].startswith("SYNTHETIC") for row in parsed["records"])


def test_irregular_and_sparse_indicators_are_deliberately_present_in_fixture():
    assert should_skip("irregular", 0, 2)
    assert should_skip("insufficient", 0, 1)
    assert not should_skip("insufficient", 1, 1)
