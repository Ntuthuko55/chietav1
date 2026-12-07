# Forecasting methodology

## Method selection

| Data pattern | Method | Calculation |
| --- | --- | --- |
| `sum` or `additive` with usable period values | Recent-period additive mean | Add the mean of up to three latest valid period actuals to current cumulative actual for each configured remaining period. |
| Four or more comparable non-additive observations | Linear trend | Ordinary least-squares line over observations, extrapolated for the remaining configured horizon. |
| Two or three comparable non-additive observations | Moving average | Repeat the arithmetic mean of up to three latest values. |
| Fewer than two observations | Unavailable | Return `insufficient_data` and no forecast points. |

The method string and selection explanation are stored per result. All arithmetic is projected over persisted period actuals. Lower-is-better indicators invert target comparison and achievement ratio where the existing calculation-method description explicitly marks lower as better; the source calculation engine remains unchanged.

## Evaluation and safeguards

Backtesting uses an expanding window: each prediction is made from earlier observations only. MAE and RMSE are returned when an evaluated point exists. MAPE is returned only when the input series has no zero or near-zero values. There is no future-period leakage in the backtest loop.

`likely_to_achieve` means the estimate meets the stored annual target in the method's direction. `at_risk` means current actual meets the target but the estimate does not. `unlikely_to_achieve` means both current and projected values miss it. Missing target, zero denominator, or insufficient history yields `insufficient_data`. These are simple analytical labels, not approved CHIETA risk thresholds.

No confidence interval is represented as a statistical confidence claim. `sufficiency` is a data-volume indicator only. Forecast output is always labelled as an estimate.
