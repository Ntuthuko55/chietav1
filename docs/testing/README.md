# Testing

Phase 2 and Phase 3 checks cover identity contracts, permissions and security helpers, catalogue upload/profiling/mapping helpers, frontend login/MFA interaction, the responsive shell and design-system foundations. Live database acceptance requires a configured PostgreSQL instance and is not replaced by the unit suite. Real Q2 APP upload acceptance also requires an approved workbook and a configured malware scanner. Use the documented local runtime versions and install development dependencies first.

## Frontend

Run from `frontend`. In Windows PowerShell, replace `npm` and `npx` with `npm.cmd` and `npx.cmd`.

```bash
npm run lint
npm run typecheck
npm run test
npm run build
npm run build-storybook
npx playwright install chromium
npm run e2e
```

Vitest and Testing Library cover component semantics and interactions. Storybook provides isolated examples and the Accessibility panel. Playwright starts or reuses the local API, frontend and Storybook and checks the A-01 sign-in screen, legacy development diagnostics, protected routing, reflow and browser accessibility. The API runner uses `backend/.venv` by default. Set `CHIETA_PYTHON` to the path of a different Python interpreter if needed.

On Linux, `npx playwright install --with-deps chromium` can also install the required system libraries. For local testing with installed Google Chrome, set `CHIETA_BROWSER_CHANNEL=chrome`. In PowerShell, use `$env:CHIETA_BROWSER_CHANNEL = 'chrome'` before running the tests.

## Backend

From `backend` on macOS or Linux:

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest
```

From `backend` on Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
```

Backend unit tests cover endpoint contracts, role permissions, settings guards, PostgreSQL URL validation and cryptographic helpers without requiring a persistent server. The integration folder is reserved for checks that require a configured database. Compile Alembic offline for a schema-only review with `python -m alembic upgrade head --sql`; this does not prove a live connection or migration against the target database.

The Phase 3 journey reads the human-editable `synthetic_q2_app_sample.xlsx` and the watermarked `synthetic_test_evidence_not_authorisation.pdf` from `backend/tests/fixtures/phase3/`, then uploads their real bytes through the API. It uses an isolated loopback review database and a scanner stub scoped to that test; this verifies file ingestion logic but does not test ClamAV or provide real authorisation. Never use the PDF as evidence for operational data.

The journey also checks rejected uploads without a CSRF token, quarantine while the scanner is unavailable, retry after a clean scan, rejection of an uploader's approval attempt, and the approved dataset's schema, profile, access metadata and version history. Set `CHIETA_INTEGRATION_DATABASE_URL` only to a disposable loopback PostgreSQL database whose name contains `review`: this test replaces its application tables. Run `python -m pytest tests/integration/test_phase3_journey.py -q` from `backend`. Migration execution must be checked separately with `alembic upgrade head` and `alembic check` on a fresh disposable database.

Run `node scripts/check-js-licenses.mjs` and `backend/.venv/Scripts/python.exe scripts/check-python-licenses.py` from the repository root for the licence gates (use `.venv/bin/python` on Linux). Audit JavaScript packages with `npm audit --audit-level high` from `frontend`. Audit the entire installed backend environment with `.venv/Scripts/python.exe -m pip_audit --local` from `backend`, including pip and setuptools; a requirements-only audit can miss vulnerable installation tools.

## Manual accessibility walkthrough

1. Open `/dev/status`. Press Tab to show the skip link, activate it and verify that focus reaches the main content. This route is a development diagnostic page; the application route `/` opens sign-in.
2. Change the theme with the keyboard. Check visible focus, text contrast and explicit selected states in system, light, dark and high contrast. Reload to check the saved preference.
3. Open a Storybook menu, dialog, sheet and tab group. Check expected Tab or arrow-key movement, Escape where applicable and focus restoration.
4. Check form labels, errors, feedback and status text with NVDA or VoiceOver. Verify that icon-only actions have an accessible name.
5. Test at 200% zoom and at a 320 px viewport. Check that content remains readable and that intentional table scrolling stays within its container. Exercise Storybook’s tablet and mobile presets.
6. Enable the system reduced-motion setting and verify that transition effects stay minimal.
7. With a seeded development account, check password failure lockout, authenticator setup, recovery-code use, policy acknowledgement, role-filtered navigation, CSRF rejection, session expiry and database outage handling. Use synthetic accounts only.

The design specification uses WCAG 2.1 AA and a zero serious or critical axe violation target. Automated scans support manual keyboard and assistive-technology checks.
