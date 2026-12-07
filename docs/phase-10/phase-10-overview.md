# Phase 10 overview

## Assessment and architecture plan

Phase 10 extends the existing React/TypeScript and FastAPI modular monolith. It reuses the catalogue's dataset versions, ingestion findings and lineage nodes; the APP validation module's validation history; the shared audit event store; and the existing API health and database connection checks. It does not duplicate those records.

New persisted records cover registered data sources, data dictionary entries/history, configurable quality rules/runs/issues, integration attempts, job definitions/runs and worker heartbeats. The API remains the only access path to these records. Mutations require CSRF-protected authenticated requests, server-side permissions and audit events. Phase 10 migrations are `df47a910c6b2`, `ea91bc340d72` and `a6e0b4c92f31`, based on Phase 9 revision `c91de24b7a60`.

The E-32 to E-41 routes are registered in the protected application shell and permission-aware navigation. Their shared React page fetches live API results and provides loading, error and empty states. Do not treat a registered definition as proof that an external connector, scheduler, backup, or metrics provider is operational.

## Current implementation boundary

Implemented now: governance overview from persisted counts, catalogue quality status/findings, profile-based validation runs and issue assignment/resolution for both catalogue ingestion findings and governance-rule issues, six profile-backed quality rule types, data dictionary create/update/list/history, source registration/update and persisted unsuccessful connector attempts, durable worker-backed quality jobs, existing catalogue lineage lookup with dataset access check, audit event listing, API/database/storage/worker health, explicit unavailable responses for unconfigured operations, and evidence-based readiness assessment. `is_synthetic` is persisted on source/job records and is returned to clients. The GitHub Actions workflow now starts an ephemeral PostgreSQL service for Phase 10 migration and worker/access integration coverage.

Not implemented or not configured: raw-value allow-list and referential-integrity checks, complete accuracy/consistency/timeliness dimensions, live external connectors, job handlers other than quality validation, APP validation unification, infrastructure metrics and centralized log-provider access, backup artifact verification and restore tests. The application reports these as unavailable or uses existing module history. It does not report POPIA compliance or production approval. The PostgreSQL integration test is configured in CI but has not run in this local environment.

## Applying the schema

The migration has been created but has not been applied to Supabase by this implementation. After reviewing the migration and targeting the intended development database, run from `backend`:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic current
```

Do not run these against production without the organisation's database change approval, backup and rollout procedure. Use synthetic data only in development.

## Screen routes

E-32 `/governance`; E-33 `/governance/data-quality`; E-34 `/governance/data-lineage`; E-35 `/governance/data-dictionary`; E-36 `/governance/integrations`; E-37 `/governance/scheduling`; E-38 `/governance/audit`; E-39 `/administration/system-monitoring`; E-40 `/administration/backup-recovery`; E-41 `/administration/operational-readiness`.

See [implementation summary](implementation-summary.md), [security review](security-review.md), and [testing and validation](testing-and-validation.md) for outstanding acceptance items.
