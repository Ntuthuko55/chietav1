from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from app.modules.performance.intelligence_api import _rows
from app.modules.performance.services.intelligence import aggregate, classify


def _rule(robot_id: str, minimum, maximum, priority: int):
    return SimpleNamespace(
        id=robot_id,
        robot_id=robot_id,
        label=robot_id,
        enabled=True,
        minimum=Decimal(str(minimum)) if minimum is not None else None,
        maximum=Decimal(str(maximum)) if maximum is not None else None,
        priority=priority,
        direction="any",
    )


RULES = [
    _rule("achieved", 100, None, 1),
    _rule("below-target", 0.0001, 100, 2),
    _rule("nil-achievement", 0, 0.0001, 3),
    _rule("future-target", None, None, 4),
]


def test_dashboard_rows_apply_authorisation_in_one_query_without_per_record_checks():
    class Result:
        def all(self):
            return []

    class Database:
        statement = None

        def execute(self, statement):
            self.statement = statement
            return Result()

        def scalar(self, *_args, **_kwargs):
            raise AssertionError("dashboard row loading must not authorize records one by one")

    db = Database()
    actor = SimpleNamespace(
        user=SimpleNamespace(id=uuid4()),
        permissions=frozenset({"performance:read"}),
    )

    assert _rows(actor, db, data_origin="SYNTHETIC") == []
    compiled = db.statement.compile()
    assert str(compiled).count("EXISTS") >= 1
    assert "highly_restricted" in compiled.params.values()


def _row(
    value,
    *,
    state="valid",
    method="sum",
    unit="people",
    target="100",
    actual="75",
    programme="Programme 1 - Administration",
    indicator="I-1",
):
    return SimpleNamespace(
        id=indicator,
        indicator_id=indicator,
        indicator_name=f"Indicator {indicator}",
        programme=programme,
        category="Skills",
        unit_of_measure=unit,
        financial_year="2026/27",
        reporting_period="Q1",
        annual_target=Decimal("100"),
        period_target=Decimal(target) if target is not None else None,
        period_actual=Decimal(actual) if actual is not None else None,
        cumulative_actual=Decimal(actual) if actual is not None else None,
        baseline_value=None,
        calculated_variance=None,
        calculated_achievement_percentage=Decimal(str(value)) if value is not None else None,
        calculation_method=method,
        calculation_state=state,
        reported_status=None,
        validation_status="passed",
        data_origin="SYNTHETIC",
        source_dataset_version_id="version-1",
        worksheet_name="Programme 1",
        source_row_number=2,
    )


def test_four_robot_boundaries_and_not_due_state():
    assert classify(_row(100), RULES)[0] == "achieved"
    assert classify(_row("99.99"), RULES)[0] == "below-target"
    assert classify(_row(0), RULES)[0] == "nil-achievement"
    assert classify(_row(None, state="not_due"), RULES)[0] == "future-target"
    assert classify(_row(None, state="missing"), RULES)[0] == "unclassified"


def test_programme_aggregation_keeps_different_units_separate():
    rows = [
        _row(90, unit="people", target="100", actual="90", indicator="I-1"),
        _row(
            110,
            unit="rand",
            target="1000",
            actual="1100",
            programme="Programme 2 - Research and Skills Planning",
            indicator="I-2",
        ),
    ]
    result = aggregate(rows, RULES)
    assert result["total_indicators"] == 2
    assert len(result["target_actual_by_unit"]) == 2
    assert all(len(item["programmes"]) == 4 for item in result["target_actual_by_unit"])


def test_percentages_are_not_summed_into_an_overall_achievement():
    result = aggregate([_row(90), _row(120, indicator="I-2")], RULES)
    assert result["overall_achievement_percentage"] is None
