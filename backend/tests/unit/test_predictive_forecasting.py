"""Forecast method selection, sufficiency and no-leakage evaluation tests."""

from app.modules.predictive_analytics.forecasting import backtest, forecast_series
from app.modules.predictive_analytics.router import _scenario_result


def test_short_history_uses_moving_average_and_expanding_window_backtest():
    result = forecast_series([10, 14, 12], 2, additive=False)
    assert result["method"] == "moving_average"
    assert result["values"] == [12, 12]
    # The final actual value is predicted from the mean of the first two observations.
    assert result["evaluation"] == {
        "observations": 1,
        "mae": 0.0,
        "rmse": 0.0,
        "mape": 0.0,
    }


def test_long_history_selects_linear_trend():
    result = forecast_series([2, 4, 6, 8, 10], 2, additive=False)
    assert result["method"] == "linear_trend"
    assert result["values"] == [12, 14]
    assert result["sufficiency"] == "medium"


def test_additive_forecast_projects_incremental_periods_from_cumulative_actual():
    result = forecast_series(
        [3, 4, 5, 6],
        2,
        additive=True,
        current_cumulative=18,
        period_actuals=[4, 5, 6],
    )
    assert result["method"] == "recent_period_mean_additive"
    assert result["values"] == [23, 28]


def test_insufficient_history_returns_no_forecast_value():
    result = forecast_series([7], 3, additive=False)
    assert result["status"] == "insufficient_data"
    assert result["values"] == []
    assert result["evaluation"]["mae"] is None


def test_zero_actuals_disable_mape_instead_of_dividing_by_zero():
    result = backtest([0, 0, 3])
    assert result["observations"] == 1
    assert result["mape"] is None


def test_hypothetical_additive_scenario_does_not_change_source_actuals():
    result = _scenario_result(
        "improvement_per_period",
        10,
        current=20,
        baseline=35,
        target=40,
        periods_remaining=3,
        historical_average=5,
        additive=True,
    )
    assert result["hypothetical"] is True
    assert result["scenario_forecast"] == 36.55
    assert result["baseline_forecast"] == 35
