from decimal import Decimal
from types import SimpleNamespace

from app.modules.performance.advanced_analytics_api import (
    _quarter_comparison,
    _select_kind,
)


def _row(period, value, *, unit="people", method="sum", state="valid"):
    return SimpleNamespace(
        id=f"{period}-{unit}-{method}",
        indicator_id="APP-1",
        indicator_name="Synthetic indicator",
        programme="Programme 1 - Administration",
        category="Synthetic category",
        unit_of_measure=unit,
        calculation_method=method,
        reporting_period=period,
        period_target=Decimal("100"),
        period_actual=Decimal(str(value)),
        calculated_achievement_percentage=Decimal(str(value)),
        calculation_state=state,
        annual_target=Decimal("400"),
        cumulative_actual=Decimal("150"),
        data_origin="SYNTHETIC",
    )


def _view(row, status="achieved"):
    return {
        "id": row.id,
        "indicator_id": row.indicator_id,
        "indicator": row.indicator_name,
        "achievement_percentage": str(row.calculated_achievement_percentage),
        "performance_status": status,
        "classification_label": status,
        "variance": "0",
        "calculation_state": row.calculation_state,
        "data_origin": row.data_origin,
    }


def test_quarter_comparison_marks_methodology_mismatch_incomparable():
    q1 = _row("Q1", 80, method="sum")
    q2 = _row("Q2", 85, method="ratio")
    data, improved, declined = _quarter_comparison([q1, q2], [_view(q1), _view(q2)], "Q1", "Q2")
    assert data[0]["trend"] == "incomparable"
    assert improved == 0
    assert declined == 0


def test_quarter_comparison_counts_comparable_improvement():
    q1 = _row("Q1", 80)
    q2 = _row("Q2", 90)
    data, improved, declined = _quarter_comparison([q1, q2], [_view(q1), _view(q2)], "Q1", "Q2")
    assert data[0]["trend"] == "improved"
    assert (improved, declined) == (1, 0)


def test_ahead_dashboard_uses_active_classification_status():
    row = _row("Q2", 108)
    below = _view(row, "below-target")
    achieved = {**_view(row, "achieved"), "achievement_percentage": "108"}
    selected, metrics = _select_kind("ahead-of-schedule", [row], [achieved])
    assert len(selected) == 1
    assert metrics["count"] == 1
    selected, _ = _select_kind("ahead-of-schedule", [row], [below])
    assert selected == []


def test_upcoming_readiness_does_not_claim_non_additive_schedule_status():
    row = _row("Q2", 50, method="ratio")
    selected, metrics = _select_kind("upcoming-readiness", [row], [_view(row)])
    assert selected[0]["readiness_proxy"] == "missing or schedule unavailable"
    assert "proxy" in metrics["note"]
