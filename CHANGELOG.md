# Changelog

## Phase 11 — Final integration audit and handover preparation

- Added an explicit access-step Save draft action that persists incomplete upload metadata without submitting it for authorization.
- Fixed upload column mapping state updates to capture selection values before React's deferred updater; added a regression test for mapping a profiled column.
- Added repository system audit, phase requirements traceability, functionality inventory, outstanding-gap register and explicit AC-1101–AC-1125 assessment.
- Prepared UAT plan, scenarios, test cases, result/defect registers and sign-off template. No UAT execution or client approval is claimed.
- Added deployment, environment, database migration, backup/recovery, rollback and production-readiness guides. No production target, database backup provider or deployment is claimed.
- Added technical and user handover guides and final project report. Current PostgreSQL, E2E, provider and approval limitations remain explicit.
- Updated the README to link the Phase 11 closeout package.

## Phase 10 — Enterprise governance and operational readiness

- Added E-32–E-41 governance and administration routes, permission-aware navigation, API-backed governance views, persisted metadata/source/rule/job registries, lineage access checks, audit events, health checks, and evidence-limited readiness assessment.
- Added Alembic revisions `df47a910c6b2` and `ea91bc340d72` after Phase 9 for governance records, quality history, integrations history and durable jobs. They have not been applied to Supabase by this implementation.
- Added profile-based quality validation, assigned/resolvable quality issues, dictionary snapshots, source attempt history, and an optional PostgreSQL worker for quality jobs with interval scheduling, retries and heartbeat.
- Added workflow assignment/resolution for original catalogue ingestion findings, six profile-backed quality rule types, and health checks through the configured local/S3-compatible storage adapter.
- Added revision `a6e0b4c92f31` for catalogue finding workflow metadata, plus CI coverage using an ephemeral PostgreSQL 16 service for migrations, quality execution, retries, heartbeat and API access control. The PostgreSQL integration test has not run locally in this environment.
- External connectors, infrastructure metrics/log collection and database backups remain unconfigured and are reported unavailable. See `docs/phase-10/` for scope and limitations.

## Phase 9 — Strategic performance management

- Added E-24–E-31 strategic management dashboards and persisted workflows for interventions, corrective actions, improvement plans and milestones, responsibility assignments, decisions, escalations, and effectiveness assessments.
- Added Phase 8 risk-to-intervention links, lifecycle/audit histories, dynamic server-filtered registers, configurable intervention/decision/effectiveness options, and corrective action CSV export.
- Added Alembic revision `c91de24b7a60` after Phase 8. It has not been applied to Supabase or another live database.
- Evidence is currently stored as references/descriptions; upload integration and approved CHIETA escalation policies remain outside this delivery. See `docs/phase-9/`.

## Phase 7 — Advanced performance monitoring

- Added E-08 dedicated indicator drill-down and E-09 quarterly comparison, plus shared data-driven E-10–E-15 analytical dashboards.
- Reused authorized Phase 4 APP records and Phase 5 classifications, history, evidence, audit, and formula-safe export support.
- Documented metric definitions and source-schema limits; no new database migration was required.
- The supplied Phase 7 brief ends mid-way through E-09, so E-10–E-15 details remain partial pending the complete acceptance requirements.

## Phase 8 — Predictive analytics

- Added persisted forecast runs/results, method selection, expanding-window backtesting, annual achievement, cautious additive programme aggregation, risk alerts, owned what-if scenarios, deterministic source-linked insights, and predictive PDF/XLSX exports.
- Added React predictive screens and eight synthetic APP workbook sources under `data/synthetic/predictive`.
- Added Alembic revision `8a2f1c7e4b90`; it has not been applied to a database by this implementation.
- Forecasts are estimates with no statistical confidence interval. Programme projections and risk detection intentionally report limits where current metadata cannot support stronger conclusions. See `docs/phase-8/`.

## Phase 5 — Performance intelligence

- Added E-01 organisational performance overview and unit-aware programme comparisons over authorised persisted APP records.
- Added E-07 paginated APP scorecard, indicator detail, protected evidence references, and XLSX/PDF exports.
- Added E-20 versioned four-robot rule configuration, isolated rule testing, review/approval/activation workflow, and append-only classification history.
- Added migration `f2a4b6201d13` with explicitly provisional development thresholds; official CHIETA classification decisions remain outstanding.
- Added Phase 5 architecture, metric, API, synthetic-data, and acceptance documentation.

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
