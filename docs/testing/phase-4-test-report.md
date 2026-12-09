# Phase 4 test report

## Checks completed in this workspace

- Backend lint and formatting: Ruff passed; all 125 Python files are formatted.
- Backend unit tests: 66 passed. The two integration tests are skipped by the plain unit command unless isolated database URLs are supplied.
- Isolated PostgreSQL: both integration tests passed on a fresh temporary cluster. Alembic applied the complete chain through `a6e0b4c92f31`; `alembic check` reported no model/schema drift.
- Synthetic APP journey: uploaded and profiled the workbook; approved it as a Data Owner; confirmed that an owner cannot run validation; validated it as an analyst; checked eight rules, saved versioned results, scorecard fields and source evidence; generated PDF and XLSX exports.
- Configured database health: read-only `SELECT 1` succeeded and reported revision `a6e0b4c92f31`. No migration was applied to that configured database.
- Configured ClamAV health: `PING` returned `PONG`. The isolated upload tests stub scanning; clean/infected scanner acceptance is still open.
- Frontend Vitest: 77 tests passed across 25 files. ESLint, TypeScript typecheck and production Vite build passed.
- Browser checks: all 17 Playwright checks passed with one worker, including the authorised-record landing view, local CSV preview, responsive states, keyboard navigation and Storybook accessibility groups.
- Storybook build passed. The managed sandbox denied parent-directory reads; it passed when run outside the sandbox.
- Licence policy passed for 554 frontend dependency entries and 83 installed Python distributions. `npm audit --audit-level high` and `pip-audit --local` found no known vulnerabilities.

## Remaining acceptance work

The UI/UX inventory still has 39 screens without dedicated routes. The client BRD and UI/UX PDF are submitted for review, not signed acceptance. CHIETA must confirm the prototype topic, metric definitions and thresholds, data purpose, role matrix and UAT criteria. No authorised operational Q2 dataset was supplied, so no real-data prototype or business acceptance is claimed. The local scanner responded, but its approved production assignment and infected-file UAT are not verified. Production OIDC, deployment, backup/restore, monitoring, external adapters, security review and stakeholder sign-off remain open. The browser tests stub identity and performance responses; they do not constitute full authenticated browser-to-database acceptance.
