# Database migration guide

## Current repository state

The Alembic chain has a single head `a6e0b4c92f31`, following Phase 9 `c91de24b7a60` and Phase 10 revisions `df47a910c6b2`, `ea91bc340d72`, `a6e0b4c92f31`. On 8 December 2026 the configured database was read-only checked at revision `a6e0b4c92f31`. This check does not identify or authorize a production target. The complete chain was migrated only in an isolated temporary database for integration testing; no migration was issued to the configured target during this audit. Confirm target, backup and change approval before any shared/production migration.

## Safe development procedure

1. Start an isolated PostgreSQL instance using the local Compose file in `backend/compose.yml` only where Docker is supported; alternatively use a disposable local PostgreSQL installation.
2. Create a database reserved for review. Never use production/shared connection strings.
3. From `backend`, activate/configure the project environment and point `DATABASE_URL` or the dedicated test URL only at the disposable database.
4. Inspect `python -m alembic history` and `python -m alembic heads`; preserve a snapshot before migration.
5. Run `python -m alembic upgrade head`, then `python -m alembic current` and `python -m alembic check`.
6. Run the corresponding PostgreSQL integration tests and inspect schema/data effects. Current Phase 10 test instructions are in `../phase-10/testing-and-validation.md`.
7. Destroy/reset only the disposable database after preserving needed non-sensitive test evidence.

Production migration requires a reviewed backup, maintenance/locking plan, named operator, tested rollback/forward-fix decision and approved change window. Do not downgrade a shared database without explicit DBA review. Phase 11 has not executed these steps against a database.
