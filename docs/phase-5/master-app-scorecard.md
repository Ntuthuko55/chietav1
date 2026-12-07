# E-07 Master APP Indicator Scorecard

Route: `/performance/scorecard` (screen DB-25F).

The scorecard applies server-side year, period, programme, origin, free-text, category, unit and status filtering. Results are paginated and sortable by a constrained server allow-list. The current page shows source records from the latest available dataset version for each dataset/indicator/year/period combination.

The indicator panel shows the persisted target, actual, variance, achievement, classification explanation, validation findings and dataset link. Source-cell references are retrieved from a separate endpoint and require `app.evidence.read`; the endpoint does not return source values. Classification history is scoped to the selected canonical record.

XLSX and PDF exports apply the visible query filters and label synthetic data. Cumulative target is unavailable in the current Phase 4 canonical schema and is displayed as unavailable rather than inferred from annual targets.
