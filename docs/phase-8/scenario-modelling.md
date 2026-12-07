# Scenario modelling

Scenarios are owned by the creating user and store target type, target identifier, financial year, origin, scenario type, bounded assumptions, result and the baseline forecast-run reference. Re-running the same scenario uses a currently visible saved forecast; the saved result describes its provenance and assumptions.

Supported scenario types:

- `continue_trend`: use the saved baseline forecast.
- `historical_average`: repeat the mean of comparable persisted period actuals (additive values are added to current cumulative actual).
- `improvement_per_period`: apply a caller-supplied percentage change per remaining period to the baseline estimate; additive indicators adjust each remaining baseline increment.
- `required_rate`: calculate the additive units per period or compounded percentage needed to meet the annual target.

Every output sets `hypothetical: true`. No endpoint updates `app_performance_records`, annual targets or approved reporting data. Programme scenarios are available only when the programme can be validly aggregated as additive indicators in one unit.
