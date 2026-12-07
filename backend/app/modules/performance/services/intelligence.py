"""Shared, database-record-based aggregations for Phase 5 performance screens."""

from collections import Counter, defaultdict
from decimal import Decimal

from app.modules.performance.engine.calculations import decimal_value
from app.modules.performance.models import AppPerformanceRecord

ROBOTS = (
    ("achieved", "Achieved", "#1e8e3e"),
    ("below-target", "Below target", "#e8a317"),
    ("nil-achievement", "Nil achievement", "#d93025"),
    ("future-target", "Future target", "#1a73e8"),
)
PROGRAMMES = (
    "Administration",
    "Research and Skills Planning",
    "Occupationally Directed Programmes",
    "Education and Training Quality Assurance",
)


def numeric(row: AppPerformanceRecord, field: str) -> Decimal | None:
    return decimal_value(getattr(row, field, None))


def classify(
    row: AppPerformanceRecord,
    rules: list[object],
    *,
    direction: str | None = None,
) -> tuple[str, str, object | None]:
    value = numeric(row, "calculated_achievement_percentage")
    if row.calculation_state == "not_due":
        rule = next(
            (item for item in rules if item.robot_id == "future-target" and item.enabled), None
        )
        return (
            "future-target",
            "The Phase 4 calculation marked this indicator not due for the selected period.",
            rule,
        )
    if value is None:
        return (
            "unclassified",
            f"No comparable achievement percentage is available ({row.calculation_state}).",
            None,
        )
    direction = direction or (
        "lower_is_better"
        if "lower" in (row.calculation_method or "").lower()
        else "higher_is_better"
    )
    ordered = sorted((item for item in rules if item.enabled), key=lambda item: item.priority)
    for rule in ordered:
        if rule.robot_id in {"future-target", "unclassified"}:
            continue
        if getattr(rule, "methodology", None) and rule.methodology != row.calculation_method:
            continue
        if rule.direction != direction and rule.direction != "any":
            continue
        if (rule.minimum is None or value >= Decimal(rule.minimum)) and (
            rule.maximum is None or value < Decimal(rule.maximum)
        ):
            return (
                rule.robot_id,
                (
                    f"{rule.label}: {value}% achievement is within the configured "
                    f"threshold {rule.minimum}–{rule.maximum}."
                ),
                rule,
            )
    return "unclassified", f"No enabled {direction} rule matched {value}% achievement.", None


def row_view(row: AppPerformanceRecord, rules: list[object] | None = None) -> dict[str, object]:
    rules = rules or []
    robot, explanation, rule = classify(row, rules)
    target, actual = numeric(row, "period_target"), numeric(row, "period_actual")
    variance = (
        actual - target
        if actual is not None and target is not None
        else numeric(row, "calculated_variance")
    )
    data_issue = row.calculation_state in {
        "invalid",
        "missing",
        "zero_denominator",
        "unknown_methodology",
    }
    quality = (
        f"calculation {row.calculation_state.replace('_', ' ')}"
        if data_issue
        else row.validation_status
    )
    return {
        "id": str(row.id),
        "indicator_id": row.indicator_id,
        "indicator": row.indicator_name,
        "programme": row.programme,
        "category": row.category,
        "unit": row.unit_of_measure,
        "financial_year": row.financial_year,
        "reporting_period": row.reporting_period,
        "annual_target": str(row.annual_target) if row.annual_target is not None else None,
        "baseline": str(row.baseline_value) if row.baseline_value is not None else None,
        "period_target": str(row.period_target) if row.period_target is not None else None,
        "period_actual": str(row.period_actual) if row.period_actual is not None else None,
        "cumulative_target": None,
        "cumulative_actual": str(row.cumulative_actual)
        if row.cumulative_actual is not None
        else None,
        "variance": str(variance) if variance is not None else None,
        "achievement_percentage": str(row.calculated_achievement_percentage)
        if row.calculated_achievement_percentage is not None
        else None,
        "calculation_method": row.calculation_method,
        "calculation_state": row.calculation_state,
        "reported_status": row.reported_status,
        "performance_status": robot,
        "classification_label": rule.label if rule else robot.replace("-", " ").title(),
        "classification_explanation": explanation,
        "rule_id": str(rule.id) if rule else None,
        "data_quality_status": quality,
        "concern_reason": (
            f"Calculation state: {row.calculation_state.replace('_', ' ')}" if data_issue else None
        ),
        "data_origin": row.data_origin,
        "source": {
            "dataset_version_id": str(row.source_dataset_version_id),
            "worksheet": row.worksheet_name,
            "row": row.source_row_number,
        },
    }


def aggregate(rows: list[AppPerformanceRecord], rules: list[object]) -> dict[str, object]:
    items = [row_view(row, rules) for row in rows]
    distinct = {str(row["indicator_id"]): row for row in items if row["indicator_id"]}
    values = list(distinct.values())
    counts = Counter(row["performance_status"] for row in values)
    valid = [row for row in values if row["achievement_percentage"] is not None]
    met = [row for row in valid if Decimal(str(row["achievement_percentage"])) >= 100]
    below = [row for row in valid if Decimal(str(row["achievement_percentage"])) < 100]
    concerns = [
        row
        for row in values
        if row["calculation_state"]
        in {"invalid", "missing", "zero_denominator", "unknown_methodology"}
        or row["data_quality_status"] not in {"valid", "passed", "clean"}
    ]
    programs: dict[str, list[dict[str, object]]] = defaultdict(list)
    for item in values:
        programs[str(item["programme"] or "Unassigned")].append(item)
    summaries = []
    by_unit: dict[str, dict[str, list[dict[str, object]]]] = defaultdict(lambda: defaultdict(list))
    for name in PROGRAMMES:
        group = [
            item
            for group_rows in programs.items()
            if name.casefold() in group_rows[0].casefold()
            for item in group_rows[1]
        ]
        comparable = [
            item
            for item in group
            if item["period_target"] is not None and item["period_actual"] is not None
        ]
        additive = [
            item
            for item in comparable
            if str(item["calculation_method"] or "").lower() in {"sum", "additive"}
        ]
        for item in additive:
            by_unit[str(item["unit"] or "Unspecified")][name].append(item)
        group_distribution = dict(Counter(item["performance_status"] for item in group))
        classification_priority = (
            "nil-achievement",
            "below-target",
            "unclassified",
            "achieved",
            "future-target",
        )
        classification = next(
            (status for status in classification_priority if group_distribution.get(status)),
            "unclassified",
        )
        units = {str(item["unit"] or "Unspecified") for item in additive}
        target = (
            sum((Decimal(str(item["period_target"])) for item in additive), Decimal(0))
            if additive and len(units) == 1
            else None
        )
        actual = (
            sum((Decimal(str(item["period_actual"])) for item in additive), Decimal(0))
            if additive and len(units) == 1
            else None
        )
        note = (
            "Additive indicators only."
            if len(units) <= 1
            else "Multiple units are present; no combined total is shown."
        )
        summaries.append(
            {
                "programme": name,
                "total_indicators": len(group),
                "valid_reported": sum(item["achievement_percentage"] is not None for item in group),
                "additive_target": str(target) if target is not None else None,
                "additive_actual": str(actual) if actual is not None else None,
                "meeting_target": sum(item in met for item in group),
                "below_target": sum(item in below for item in group),
                "distribution": group_distribution,
                "performance_classification": classification,
                "aggregation_note": note,
            }
        )
    unit_comparisons = []
    for unit, programme_rows in sorted(by_unit.items()):
        unit_comparisons.append(
            {
                "unit": unit,
                "programmes": [
                    {
                        "programme": name,
                        "target": str(
                            sum(
                                (
                                    Decimal(str(item["period_target"]))
                                    for item in programme_rows.get(name, [])
                                ),
                                Decimal(0),
                            )
                        )
                        if programme_rows.get(name)
                        else None,
                        "actual": str(
                            sum(
                                (
                                    Decimal(str(item["period_actual"]))
                                    for item in programme_rows.get(name, [])
                                ),
                                Decimal(0),
                            )
                        )
                        if programme_rows.get(name)
                        else None,
                    }
                    for name in PROGRAMMES
                ],
            }
        )
    return {
        "data_origin": next(iter({row.data_origin for row in rows}), "UNCLASSIFIED"),
        "total_indicators": len(values),
        "valid_reported": len(valid),
        "meeting_target": len(met),
        "below_target": len(below),
        "ahead_of_schedule": sum(
            Decimal(str(item["achievement_percentage"])) > 100 for item in valid
        ),
        "data_quality_concerns": len(concerns),
        "overall_achievement_percentage": None,
        "readiness": "Needs review" if concerns else ("Ready" if values else "No records"),
        "distribution": [
            {
                "status": key,
                "label": next((rule.label for rule in rules if rule.robot_id == key), label),
                "colour": next(
                    (getattr(rule, "colour", colour) for rule in rules if rule.robot_id == key),
                    colour,
                ),
                "count": counts.get(key, 0),
            }
            for key, label, colour in ROBOTS
        ]
        + (
            [
                {
                    "status": "unclassified",
                    "label": "Unclassified",
                    "colour": "#7a7383",
                    "count": counts.get("unclassified", 0),
                }
            ]
            if counts.get("unclassified")
            else []
        ),
        "programmes": summaries,
        "target_actual_by_unit": unit_comparisons,
        "attention": sorted(
            [
                item
                for item in values
                if item["performance_status"] in {"below-target", "nil-achievement", "unclassified"}
                or item["calculation_state"]
                in {"invalid", "missing", "zero_denominator", "unknown_methodology"}
                or item["data_quality_status"] not in {"valid", "passed", "clean"}
            ],
            key=lambda item: (
                item["calculation_state"]
                not in {"invalid", "missing", "zero_denominator", "unknown_methodology"},
                item["performance_status"] == "below-target",
            ),
        )[:100],
        "records": values,
    }
