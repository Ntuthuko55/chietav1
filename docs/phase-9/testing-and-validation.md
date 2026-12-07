# Phase 9 validation

## Verification performed (6 December 2026)

- Backend unit tests: **57 passed**.
- Frontend unit tests: **46 passed across 18 files**.
- Frontend TypeScript typecheck, ESLint and production build passed. Vite reported a large JavaScript chunk advisory and third-party Zod annotation warnings.
- Ruff checks and format verification passed.
- Alembic generated offline SQL through `c91de24b7a60` without connecting to a database.
- On 7 December 2026, the migration was applied to Supabase; `alembic current` returned `c91de24b7a60 (head)` and all 11 Phase 9 tables were confirmed through a read-only catalog query.
- OpenAPI JSON and generated TypeScript types were refreshed. The generator still reports existing ambiguous Phase 7 paths and a password-reset response warning.

Validation should include:

- Backend unit coverage for lifecycle transitions, request validation, option configuration, and visibility/permission rules.
- Frontend typecheck, lint, unit tests and production build.
- Ruff check/format and Python unit suite.
- Import/OpenAPI generation and TypeScript schema generation.
- Offline Alembic SQL generation through `c91de24b7a60`.
- A disposable PostgreSQL migration, API journey, role matrix, audit review, evidence-service integration review, browser accessibility pass and CSV download review before production use.

The database migration is confirmed. Full role-by-role browser review, evidence-service integration, accessibility review and operational business acceptance remain follow-up work.
