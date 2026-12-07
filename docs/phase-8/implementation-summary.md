# Phase 8 implementation summary

## Delivered

- Forecast run, result, alert, scenario and traceable insight persistence with Alembic migration `8a2f1c7e4b90`.
- Versioned deterministic forecasting: additive recent-period projection, linear trend for longer comparable series, and moving average for short series. Fewer than two usable observations produce an insufficient-data result. Expanding-window evaluation reports MAE/RMSE and omits MAPE when actual values are near zero.
- Calendar-aware annual achievement, stored method/reason/evidence, origin separation, permission checks and audit events.
- Programme totals only when all included indicators are additive and use the same unit; otherwise the API explains why no total is available.
- Persisted performance and data-quality alerts, owned hypothetical scenarios, deterministic source-linked insights, and PDF/XLSX export endpoints.
- React routes and API-backed dashboard, annual results, indicator/programme detail, risk, scenario, insight and report views. Filters include financial year, period, programme, indicator, category and data origin.
- Eight reproducible synthetic APP workbooks plus manifest and instructions under `data/synthetic/predictive`. They are isolated as `SYNTHETIC` and must be ingested through the existing catalogue/APP workflow.
- Phase 8 user, API, methodology, database and validation documentation. OpenAPI and generated TypeScript schema refreshed.

## Verification performed (6 December 2026)

- Backend unit tests: **53 passed** (7 dependency/runtime deprecation warnings).
- Frontend unit tests: **43 passed across 17 files**.
- Frontend TypeScript typecheck, ESLint and production build passed. Vite emitted a large-bundle advisory and third-party annotation warnings.
- Ruff checks and Python format check passed.
- Alembic generated the complete migration SQL offline through `8a2f1c7e4b90`; application import/OpenAPI generation succeeded with 149 paths. OpenAPI TypeScript generation succeeded with existing Phase 7 path ambiguity and auth-response warnings.
- Synthetic workbook generator ran and wrote all eight workbooks with a checksum manifest.

## Not verified or not implemented

- The migration has **not** been applied to Supabase or another live PostgreSQL database. Synthetic rows have **not** been persisted. AC-804 and live AC-803 remain outstanding; AC-805's live data journey cannot be confirmed until ingestion and forecasting are exercised against a test database.
- No real browser or end-to-end journey, role-by-role permission matrix, production accessibility review, or actual PDF/XLSX download review was run. Endpoint generation exists, but export rendering is not acceptance-tested.
- The repository has no background job queue; forecast work currently runs synchronously. There are no statistical confidence intervals, configurable model registry/thresholds, strategic-outcome filter, or anomaly/recency/critical-risk rules. Risk level rules are limited to forecast status and data quality.
- Programme aggregation is intentionally limited to additive indicators sharing one unit. No external AI provider is configured; deterministic, evidence-linked insights are available. No causal conclusions are generated.
- Forecast method and status choices are technical defaults, not approved CHIETA policy. Operational use needs authorised data, approved methods and stakeholder validation.

## Acceptance status

| Criteria | Status |
|---|---|
| AC-801, AC-802 | App imports/builds; available backend and frontend unit suites pass. A live startup and full Phase 1–7 business regression were not run. |
| AC-803 | Migration renders offline; live migration application remains outstanding. |
| AC-804, AC-805 | Synthetic workbooks and persisted-data forecast path are implemented; database ingestion and end-to-end persistence remain outstanding. |
| AC-806–AC-810 | Forecast selection, insufficient-data state, estimate labeling, metadata and no-leakage backtesting are implemented and unit-tested. |
| AC-811 | Partially implemented: only same-unit additive aggregation is supported; other groups return an explanation. |
| AC-812–AC-818 | Calendar-aware predictions, separate data-quality warnings, scenarios and deterministic traceable insights are implemented; live role journey is unverified. |
| AC-819 | PDF and Excel endpoints are implemented; actual downloads/rendering remain unverified. |
| AC-820, AC-821 | Permission enforcement and audit events are implemented; full permission matrix and live audit review remain unverified. |
| AC-822 | Backend and frontend unit suites pass; browser end-to-end tests were not run. |
| AC-823 | Phase 8 documentation is present. |
| AC-824 | Automated suites pass; this is not proof of full operational regression. |

Technical implementation is not formal CHIETA business acceptance.
