# Deployment guide

## Current deployment status

There is no configured production target or deployment manifest in this repository. CI and `backend/compose.yml` support development checks; neither is a production deployment. Do not deploy from this guide until a target, network/security design, secret store, operator and release approval are named.

## Release sequence for an approved environment

1. Build an immutable frontend/backend release from a reviewed commit; retain dependency and vulnerability reports.
2. Provision isolated PostgreSQL, private object storage, scanner, identity provider, secret manager and telemetry according to approved architecture.
3. Validate configuration without exposing secret values; verify health and access controls.
4. Take and verify a pre-change database backup. Review the migration plan against a restored disposable copy.
5. Apply Alembic migrations using the release artifact and a controlled deployment identity. Confirm `alembic current` equals the expected revision and inspect application health.
6. Deploy API and separately supervised worker processes; check logs, metrics, queue heartbeat and readiness.
7. Run approved smoke/UAT cases and rollback decision gate. Record operator, times, revisions and evidence.

Never use the isolated integration-test URL against Supabase or another shared database. Follow `database-migration-guide.md`, `backup-and-recovery-guide.md` and `rollback-procedure.md`.
