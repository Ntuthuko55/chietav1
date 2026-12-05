"""Decimal based calculations that preserve invalid and undefined states."""

from decimal import Decimal, InvalidOperation


def _format_decimal(value: Decimal | None) -> str | None:
    return format(value.normalize(), "f") if value is not None else None


def decimal_value(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() else None


def calculate(method: str, values: dict[str, object]) -> dict[str, str | None]:
    method = method.strip().lower().replace(" ", "_")
    method = "sum" if method == "additive" else method
    actual = decimal_value(values.get("period_actual"))
    target = decimal_value(values.get("period_target"))
    annual_actual = decimal_value(values.get("cumulative_actual"))
    annual_target = decimal_value(values.get("annual_target"))
    baseline = decimal_value(values.get("baseline_value"))
    if method not in {"sum", "average", "latest", "percentage", "ratio", "weighted", "milestone"}:
        state = "unknown_methodology"
    elif values.get("not_applicable"):
        state = "not_applicable"
    elif values.get("not_due"):
        state = "not_due"
    elif values.get("invalid"):
        state = "invalid"
    elif actual is None or target is None:
        state = "missing"
    elif target == 0:
        state = "zero_denominator"
    else:
        state = "valid"
    variance = (
        actual - target if state == "valid" and actual is not None and target is not None else None
    )
    achievement = (
        actual / target * Decimal(100)
        if state == "valid" and actual is not None and target is not None
        else None
    )
    annual_progress = (
        annual_actual / annual_target * Decimal(100)
        if annual_actual is not None and annual_target not in (None, Decimal(0))
        else None
    )
    return {
        "methodology": method,
        "state": state,
        "calculated_variance": _format_decimal(variance),
        "calculated_achievement_percentage": _format_decimal(achievement),
        "annual_progress_percentage": _format_decimal(annual_progress),
        "baseline_value": _format_decimal(baseline),
    }
