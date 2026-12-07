# Database changes

Alembic revision `8a2f1c7e4b90` follows Phase 5 head `f2a4b6201d13`.

- `forecast_runs`: period, origin, algorithm version, source version IDs, reproducibility snapshot, actor and timestamp.
- `forecast_results`: one indicator result per run, saved method, estimate, annual target comparison, history/forecast chart points, sufficiency, data-quality state, backtest and source record IDs.
- `performance_risk_alerts`: dated performance/data-quality alerts linked to a result and identifying actor.
- `predictive_scenarios`: owner, scope, assumptions, result and source forecast run.
- `performance_insights`: deterministic insight facts, interpretation, consideration, source IDs and generator.

Indexes cover run scope/date, run/indicator, programme/status, risk origin/date, scenario owner/date and insight scope/date. Five `predictive:*` permissions are inserted and assigned to Board read, Executive, Analyst and Performance Officer according to their intended actions. The migration does not seed synthetic APP rows and has not been applied to any database by this implementation run.
