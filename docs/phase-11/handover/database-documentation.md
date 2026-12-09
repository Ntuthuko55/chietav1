# Database documentation

PostgreSQL is the supported persistence engine. SQLAlchemy models are within backend feature modules; Alembic configuration and revisions are under `backend/alembic/`. The repository's sole Alembic head is `a6e0b4c92f31`. On 8 December 2026 the configured database responded at that revision in a read-only check. This does not identify or approve the shared/production target. Isolated full-chain migration and integration checks passed; no migration or recovery drill was performed against a shared/production target.

Use `../deployment/database-migration-guide.md` for safe isolated migration. There is no generated ER diagram or approved production backup/restore configuration in this handover. Derive schema details from current models/migrations and confirm with PostgreSQL before operational use. Do not assume a migration's existence means it has run.
