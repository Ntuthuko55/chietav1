# Database documentation

PostgreSQL is the supported persistence engine. SQLAlchemy models are within backend feature modules; Alembic configuration and revisions are under `backend/alembic/`. The repository's sole Alembic head is `a6e0b4c92f31` in the recorded Phase 10 state. The Phase 9 report records shared Supabase at `c91de24b7a60`; Phase 10 revisions are not applied there.

Use `../deployment/database-migration-guide.md` for safe isolated migration. There is no generated ER diagram or approved production backup/restore configuration in this handover. Derive schema details from current models/migrations and confirm with PostgreSQL before operational use. Do not assume a migration's existence means it has run.
