# Predictive analytics user guide

1. In an isolated development database, apply Alembic migrations and confirm the selected financial-year labels and reporting periods are configured.
2. Generate the Phase 8 workbooks with `backend/.venv/Scripts/python.exe -m app.scripts.generate_synthetic_forecast_history` (Windows venv path may vary). The generated manifest labels the source `SYNTHETIC`.
3. Upload each workbook through the existing catalogue, malware scan, authorisation and APP ingestion workflow. Do not insert source rows directly into production tables.
4. Open **Predictive analytics**. Select the configured financial year, current reporting period and data origin, then choose **Generate forecast**.
5. Open an indicator to inspect recorded actuals, the dashed forecast line, annual target, method, data sufficiency and backtest metrics.
6. Use **Annual achievement** for target statuses; **Early warnings and risks** to run and review separated performance/data-quality warnings; **Scenario modelling** to save hypothetical assumptions; and **Performance insights** for deterministic traceable summaries.
7. Export PDF/Excel reports only after confirming the year and origin. The report marks estimates separately from actuals and approved targets.

An insufficient-data result is expected for sparse synthetic indicators. It does not mean that indicator performance is poor. Scenarios never update official values. Do not treat estimates as approved performance without stakeholder validation.
