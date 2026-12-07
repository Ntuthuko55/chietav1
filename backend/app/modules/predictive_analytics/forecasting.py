# ruff: noqa: E501
"""Small, transparent forecasting methods with strict data sufficiency rules."""

from __future__ import annotations

from math import sqrt
from statistics import fmean

MODEL_VERSION = "chieta-forecast-v1"


def _linear_projection(values: list[float], horizon: int) -> list[float]:
    n = len(values)
    xs = list(range(n))
    x_mean = fmean(xs)
    y_mean = fmean(values)
    denominator = sum((x - x_mean) ** 2 for x in xs)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, values, strict=True)) / denominator
    intercept = y_mean - slope * x_mean
    return [intercept + slope * (n - 1 + step) for step in range(1, horizon + 1)]


def backtest(values: list[float]) -> dict[str, float | int | None]:
    """Expanding-window one-step evaluation; every prediction excludes its target point."""
    errors: list[float] = []
    percentage_errors: list[float] = []
    has_zero_or_near_zero = any(abs(value) <= 1e-9 for value in values)
    for index in range(2, len(values)):
        train = values[:index]
        prediction = fmean(train[-3:]) if len(train) < 4 else _linear_projection(train, 1)[0]
        error = values[index] - prediction
        errors.append(error)
        if abs(values[index]) > 1e-9:
            percentage_errors.append(abs(error / values[index]) * 100)
    if not errors:
        return {"observations": 0, "mae": None, "rmse": None, "mape": None}
    return {
        "observations": len(errors),
        "mae": fmean(abs(error) for error in errors),
        "rmse": sqrt(fmean(error * error for error in errors)),
        "mape": fmean(percentage_errors)
        if not has_zero_or_near_zero and len(percentage_errors) == len(errors)
        else None,
    }


def forecast_series(
    values: list[float],
    horizon: int,
    *,
    additive: bool,
    current_cumulative: float | None = None,
    period_actuals: list[float] | None = None,
) -> dict[str, object]:
    """Choose an explainable method; never return a statistical confidence interval."""
    clean = [float(value) for value in values]
    if len(clean) < 2:
        return {
            "status": "insufficient_data",
            "method": "unavailable",
            "reason": "At least two comparable valid historical reporting values are required.",
            "values": [],
            "sufficiency": "insufficient",
            "evaluation": backtest(clean),
        }
    if horizon < 0:
        raise ValueError("Forecast horizon cannot be negative")
    if horizon == 0:
        return {
            "status": "complete",
            "method": "observed_to_year_end",
            "reason": "No configured reporting periods remain in this financial year.",
            "values": [],
            "sufficiency": "high",
            "evaluation": backtest(clean),
        }
    if additive and (current_cumulative is None or not period_actuals):
        return {
            "status": "insufficient_data",
            "method": "unavailable",
            "reason": "Additive projections require a current cumulative actual and at least one valid period actual.",
            "values": [],
            "sufficiency": "insufficient",
            "evaluation": backtest(clean),
        }
    if additive:
        recent = [float(value) for value in period_actuals[-3:]]
        mean = fmean(recent)
        start = current_cumulative if current_cumulative is not None else sum(recent)
        return {
            "status": "available",
            "method": "recent_period_mean_additive",
            "reason": "Additive indicator: project each remaining period using the mean of up to three latest valid period actuals, added to the recorded cumulative actual.",
            "values": [start + mean * step for step in range(1, horizon + 1)],
            "sufficiency": "medium" if len(clean) < 5 else "high",
            "evaluation": backtest(clean),
        }
    if len(clean) >= 4:
        return {
            "status": "available",
            "method": "linear_trend",
            "reason": "Four or more comparable valid observations support a simple linear trend projection.",
            "values": _linear_projection(clean, horizon),
            "sufficiency": "high" if len(clean) >= 6 else "medium",
            "evaluation": backtest(clean),
        }
    recent = clean[-min(3, len(clean)) :]
    mean = fmean(recent)
    return {
        "status": "available",
        "method": "moving_average",
        "reason": "Two or three comparable observations are available; a simple mean of observed values is used instead of fitting a trend.",
        "values": [mean] * horizon,
        "sufficiency": "low",
        "evaluation": backtest(clean),
    }
