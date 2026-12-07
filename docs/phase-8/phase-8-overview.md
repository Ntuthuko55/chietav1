# Phase 8 overview

Phase 8 adds predictive analysis on top of the persisted Phase 4 APP records, Phase 5 rule outputs, and configured financial-year/reporting-period calendar. Forecasts, actuals, targets, and scenarios remain separate data in the API and UI. Forecasts are estimates, not CHIETA submissions or approved results.

## Module areas

- `/predictive-analytics`: saved forecast dashboard and summary.
- `/predictive-analytics/indicators/{indicatorId}`: method, history, forecast, sufficiency and expanding-window evaluation.
- `/predictive-analytics/programmes/{programmeId}`: projection where every included item is additive and shares a unit; otherwise an explanation is returned.
- `/predictive-analytics/annual-achievement`: annual target results and predicted status.
- `/predictive-analytics/risks`: persisted performance and data-quality alerts.
- `/predictive-analytics/scenarios`: owned, reproducible hypothetical scenarios.
- `/predictive-analytics/insights`: traceable deterministic summaries.
- `/predictive-analytics/reports`: PDF and Excel estimates.

The backend is under `backend/app/modules/predictive_analytics`. It reads APP records through the existing authorised Phase 5 `_rows` access path. Stored forecast results retain the source record IDs, source dataset version IDs, a compact input snapshot, financial period, origin and algorithm version. Reads recheck source access so a forecast does not bypass a later permission change.

## Boundaries

The current implementation runs short, deterministic statistical calculations in the request process because the repository has no job queue. No external AI provider is configured; deterministic insights work without one. It does not generate statistical confidence intervals. Programme totals are withheld for mixed units or non-additive methods. See the methodology and testing reports before using these estimates for decisions.
