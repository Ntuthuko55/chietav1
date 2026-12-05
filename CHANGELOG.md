# Changelog

## 0.3.0 - Phase 4 development

- Added reproducible synthetic APP workbooks and Word narratives, an APP workbook/narrative parser, Decimal calculations and eight baseline rule evaluations with independently detected discrepancy scenarios.
- Added APP record, source-evidence, validation, finding, exception and reconciliation persistence models plus a PostgreSQL Alembic migration. The migration has been rendered offline; it has not been applied to the configured Supabase database.
- Added secured performance API routes, readiness assessment, finding actions, Data Owner decisions, and formula-safe Excel and PDF report generation.
- Added the E-16 validation workspace with dataset-version selection, source evidence, dynamic KPI cards and charts, finding actions and report downloads. Added component stories and focused frontend/backend tests.
- Recorded Phase 4 gaps and external dependencies in `docs/requirements/phase-4.md`; this release does not claim full Phase 4 acceptance.

## 0.2.0

- Added PostgreSQL identity models, Alembic migration, role and permission seeds, and local synthetic account setup.
- Added cookie sessions, local development sign-in, OIDC integration points, TOTP enrolment and verification, recovery codes, session limits and security audit events.
- Added onboarding, protected role-aware application shell, search, workspace, reporting context, profile settings, saved navigation and in-app notifications.
- Added identity frontend screens and responsive desktop/mobile navigation, and documented Phase 2 setup and verification.
- Kept identity provider and legal policy approval as deployment prerequisites; no live Supabase connection is claimed.

## 0.1.0

- Initialised the React development home, three themes and the reusable CHIETA design system.
- Added Storybook documentation, responsive layout primitives, and component and browser test foundations.
- Initialised the FastAPI health and status endpoints with OpenAPI, request tracing and consistent error responses.
- Added the shared repository structure, development guides, CI and dependency licence checks.
