# Phase 4 test report

## Checks completed in this workspace

- Synthetic generator executed: 23 files generated with 58 indicators and seed `20261203`.
- Engine check over generated files: clean pair produced 0 findings in 3.037 seconds; discrepancy pair produced all D-01..D-12 in 3.138 seconds.
- Backend unit suite: `36 passed, 1 skipped` (2 dependency deprecation warnings). The skipped integration journey requires `CHIETA_INTEGRATION_DATABASE_URL` for an isolated local PostgreSQL database.
- Backend `ruff check app migrations tests` and `ruff format --check app migrations tests`: passed; 90 Python files formatted.
- Alembic SQL-only rendering through head: passed; no database connection or migration was executed.
- Frontend Vitest: `40 passed` across 16 files using `--configLoader runner` because the default config loader cannot access an ancestor directory in this managed workspace.
- Frontend ESLint and TypeScript typecheck: passed.
- Frontend production build passed with the runner config loader. Rollup emitted existing Zod annotation warnings and reported a 1.25 MB minified main JavaScript chunk.
- JavaScript and Python licence policy gates passed for 554 frontend dependency entries and 83 installed Python distributions.
- The OpenAPI snapshot contains the rule-set version/activation, dry-run, reconciliation filter and CSV export paths. TypeScript types were generated with the contract changes; generation reports one pre-existing operation without a 2XX response for the password-reset endpoint.

## Not completed

Storybook and Playwright were not run in this verification. Live PostgreSQL migration, API upload/database journey, malware scanner integration, role-permission matrix and real-data acceptance were also not run. The normal Vite command is restricted by this managed workspace; `vite build --configLoader runner` passed. See [Phase 4 status](../requirements/phase-4.md) before treating any criterion as accepted.
