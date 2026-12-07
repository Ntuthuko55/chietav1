# Forecasting engine

The pure forecasting methods are in `backend/app/modules/predictive_analytics/forecasting.py`; API orchestration and persistence are in `router.py`.

1. Read source records through the existing authorised Phase 5 service, with an explicit data origin.
2. Resolve the selected year and ordered periods from `financial_years` and `reporting_periods`; never infer a January-based calendar.
3. Keep one indicator's source versions, units and calculation methods separate. For duplicate period records, select the newest ingestion run.
4. Keep comparable valid observations. Invalid/missing calculation states are not converted to zero.
5. Select a method based on data type and history length.
6. Generate remaining configured periods, annual estimate, method explanation and expanding-window backtest where possible.
7. Save a new immutable run and result rows. New runs do not overwrite earlier runs or modify APP source records.

Current model version: `chieta-forecast-v1`. A forecast can be unavailable. The response includes observation sufficiency, reporting completeness, data quality status, method and reason. It intentionally omits confidence bounds because these methods do not establish a defensible statistical interval.

Runs are synchronous and intended for bounded APP datasets. If production workloads become large, move orchestration to an approved background-job service while keeping the pure forecast service and persistence contract.
