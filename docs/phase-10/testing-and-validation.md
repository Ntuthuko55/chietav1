# Testing and validation

## Checks run in this implementation pass

- Backend unit suite: 65 passed.
- Local PostgreSQL integration cases: 2 skipped because this Windows environment has no local PostgreSQL service, `psql`, Docker or Podman.
- Frontend unit suite: 50 passed across 19 test files.
- Backend Ruff lint and formatting checks: passed.
- Frontend ESLint, TypeScript typecheck and production Vite build: passed. The build reports existing dependency annotation and large-bundle warnings.
- Python `pip-audit --local`: no known vulnerabilities after updating the local backend virtualenv's pip.
- `npm audit --audit-level high`: zero vulnerabilities.
- Alembic offline PostgreSQL DDL render: passed through head `a6e0b4c92f31` (2,127 output lines); this does not apply the DDL to a database.
- Alembic reports `a6e0b4c92f31` as the single head.
- OpenAPI JSON and generated TypeScript types: regenerated. The generator still reports ambiguous pre-existing performance paths and a password-reset response without a 2xx schema.
- `git diff --check`: passed.

## PostgreSQL integration test

`tests/integration/test_phase10_governance.py` applies the full Alembic chain to a database named with `phase10_review`, verifies the revision and Phase 10 schema, runs a persisted quality job, exercises worker heartbeat/failure/retry behavior, and tests an access-controlled API issue-resolution flow. It only accepts a loopback PostgreSQL host. It has not run locally in this environment.

The GitHub Actions workflow now provisions an ephemeral PostgreSQL 16 service and runs that integration test against `chieta_phase10_review`. The CI job has not been executed from this workspace, so the PostgreSQL results are still pending.

For a local run, create a disposable PostgreSQL database whose name contains `phase10_review`, then from `backend` set `CHIETA_PHASE10_REVIEW_DATABASE_URL` to that loopback database and run:

```powershell
$env:CHIETA_PHASE10_REVIEW_DATABASE_URL = "postgresql+pg8000://<test-user>:<test-password>@127.0.0.1:5432/<database-containing-phase10_review>"
.\venv\Scripts\python.exe -m pytest tests\integration\test_phase10_governance.py -q
Remove-Item Env:CHIETA_PHASE10_REVIEW_DATABASE_URL
```

The test migrates the selected database. Do not set this variable to Supabase or another shared/production database.

## Still requiring external configuration or approval

- A named approved source system, technical specification, endpoint/driver requirements and authentication method are needed before implementing a real integration adapter. Current test/sync attempts remain safely recorded as unavailable.
- Existing S3-compatible storage is for catalogue files; it is not a database backup provider. No backup verification or restore evidence exists.
- The app writes structured JSON logs to stdout, but no log collection or infrastructure metrics provider is configured. No managed production worker host or process supervisor is specified.
- Full application security review, legal/governance review, security-scanner evidence, deployment approval and restore exercises require the responsible organisational owners.

Do not mark AC-1021 or AC-1022 complete until the CI PostgreSQL integration and required full regression/browser end-to-end evidence has been reviewed and passed.
