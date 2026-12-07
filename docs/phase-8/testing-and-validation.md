# Testing and validation

## Automated results (6 December 2026)

- Backend: `python -m pytest tests/unit -q` — **53 passed**, with 7 dependency/runtime deprecation warnings.
- Frontend: `npm test -- --reporter=dot` — **43 passed across 17 test files**.
- Frontend typecheck, ESLint and production build passed. Build output includes a large-bundle advisory and third-party annotation warnings.
- Ruff checks and formatting check passed.
- Alembic migration generated successfully in offline SQL mode through revision `8a2f1c7e4b90`; the migration was not applied to a live database.
- OpenAPI import/generation and TypeScript client generation passed. Generator reports existing ambiguous Phase 7 analytics paths and a password-reset response warning.

Backend unit coverage includes method selection, moving averages and linear trends, insufficient history, additive calculation, expanding-window evaluation, zero-safe MAPE, scenario isolation, and synthetic workbook origin/parsing. Frontend unit coverage checks API-provided dashboard values and CSRF-protected forecast generation.

## Synthetic source data

Run `backend/app/scripts/generate_synthetic_forecast_history.py` to regenerate the eight synthetic APP workbooks and checksum manifest under `data/synthetic/predictive`. Examples include improving, declining, stable, irregular, sparse, missing-period, exceeding-target and insufficient-history cases. The sources are marked `SYNTHETIC`. Ingest them only through the existing catalogue/APP workflow in an isolated test database with matching configured financial years and periods; the generator does not insert database rows.

## Still needs runtime verification

- Apply migration to a disposable PostgreSQL database, ingest the synthetic workbooks, generate a forecast, and confirm the persisted-data journey.
- Verify APIs and UI across authorised and unauthorised roles, confirm audit events, and review actual PDF/XLSX downloads.
- Run browser end-to-end and accessibility checks.
- Obtain business approval for forecasting/status methodology before using estimates operationally.
