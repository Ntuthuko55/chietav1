# CHIETA Data Lab

Phase 1 established the React and FastAPI foundations and CHIETA design system. Phase 2 adds PostgreSQL-backed identity, MFA, onboarding, role-aware workspace navigation, personal preferences, notifications, and reporting context. Phase 3 adds a governed data catalogue and controlled ingestion foundation, including upload safety, profiling, mapping and owner authorisation. Phase 4 adds a synthetic APP processing and validation engine, canonical records, source-cell evidence, finding and exception workflows, reconciliation review, and report exports. The full C-02 rules editor, dedicated C-06 workspace, live PostgreSQL migration/integration acceptance and authorised real-data acceptance remain pending; see [Phase 4 status](docs/requirements/phase-4.md).

## Run locally

Install Node.js 22.12 or later with npm and Python 3.11 or later. Set up PostgreSQL and the backend environment first, then open separate backend and frontend terminals. These commands use PowerShell on Windows. See the [development guide](docs/development/README.md) for database setup, MFA key generation, Bash commands and environment settings.

From `backend`, copy `.env.example` to `.env`, set `DATABASE_URL` to a newly rotated PostgreSQL URL, and generate a persistent `CHIETA_MFA_ENCRYPTION_KEY` using the command in the development guide. Do not reuse a password shared in chat. Set `CHIETA_SEED_ENABLED=true` for the one-time seed command and turn it off after seeding.

**FastAPI**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.scripts.seed_dev
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**React**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

**Storybook**

```powershell
cd frontend
npm.cmd run storybook
```

| Service          | Local address                                                              |
| ---------------- | -------------------------------------------------------------------------- |
| Data Lab         | [http://localhost:5173](http://localhost:5173)                             |
| API health       | [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health) |
| Swagger UI       | [http://localhost:8000/docs](http://localhost:8000/docs)                   |
| ReDoc            | [http://localhost:8000/redoc](http://localhost:8000/redoc)                 |
| Storybook        | [http://localhost:6006](http://localhost:6006)                             |

The development seed command creates synthetic role examples, draft policies and reporting periods. Set unique passwords when prompted. First sign-in requires a password change and any role-required authenticator setup. Use only synthetic data. Organisational sign-in and production policies remain unconfigured until CHIETA supplies the approved identity provider and legal text.

Phase 6 strategic programme dashboards are available at `/performance/programmes/1` through `/performance/programmes/4`; Programme 3 category analysis is `/performance/programmes/3/categories`. They read the same authorised persisted records as Phase 5. See [Phase 6 documentation](docs/phase-6/phase-6-architecture.md). Programme descriptions, objectives, owner fields and cumulative targets are not part of the current canonical record schema and are shown as unavailable rather than generated.

Phase 7 analytical routes include E-08 `/performance/indicators/{indicatorId}`, E-09 `/performance/comparisons/quarterly`, E-10 `/performance/reports/six-monthly`, E-11 `/performance/annual-progress`, E-12 `/performance/ahead-of-schedule`, E-13 `/performance/upcoming-readiness`, E-14 `/performance/variance`, and E-15 `/performance/high-achievement`. They use the persisted Phase 4/5 records and do not need another database migration. Some indicators such as annual forecast readiness are limited by fields not stored in the current record model. See [Phase 7 documentation](docs/phase-7/phase-7-architecture.md).

Phase 8 adds `/predictive-analytics` screens and `/api/v1/predictive-analytics` endpoints for saved forecasts, annual target estimates, risks, scenarios, deterministic traceable insights, and PDF/XLSX reports. Forecasts remain explicitly separate from actuals and approved targets. Apply Alembic head before using these screens; generate test workbooks with `python -m app.scripts.generate_synthetic_forecast_history` and ingest them through the governed catalogue workflow in an isolated test database. See [Phase 8 documentation](docs/phase-8/phase-8-overview.md).

Phase 9 adds strategic management screens at `/management/performance`, `/management/interventions`, `/management/corrective-actions`, `/management/improvement-plans`, `/management/accountability`, `/management/decisions`, `/management/escalations`, and `/management/intervention-effectiveness`. Its Alembic revision `c91de24b7a60` was applied to Supabase on 7 December 2026; the revision and all 11 Phase 9 tables were verified. See [Phase 9 documentation](docs/phase-9/phase-9-overview.md).

## Performance intelligence (Phase 5)

Apply the current Alembic migrations after Phase 4 setup with `python -m alembic upgrade head` from `backend`. The E-01 overview is at `/performance/overview`, the E-07 scorecard at `/performance/scorecard`, and E-20 provisional classification rules at `/performance/configuration/status-rules`. These screens read authorised persisted APP records and are empty until the Phase 3/4 ingestion workflow has processed a source. The initial four-robot thresholds are provisional development rules, not approved CHIETA policy. See [Phase 5 documentation](docs/phase-5/phase-5-architecture.md).

## Project guides

Phase 11 provides the final repository audit, requirements traceability, open-gap register, UAT package, deployment controls and technical/user handover. It records development/test evidence separately from items still requiring PostgreSQL verification, approved operational services, UAT and production sign-off. See [Phase 11 audit and handover](docs/phase-11/system-audit.md), [acceptance assessment](docs/phase-11/acceptance-assessment.md), and [known limitations](docs/phase-11/handover/known-limitations.md).

Phase 10 governance screens are available at `/governance` and the E-33–E-41 routes linked from that screen. The separate quality worker supports persisted profile validation and interval jobs; start it with `python -m app.modules.enterprise_governance.worker` from `backend`. The migrations are `df47a910c6b2`, `ea91bc340d72` and `a6e0b4c92f31`; they have not been applied to Supabase. CI now provisions ephemeral PostgreSQL for migration and worker/access integration checks. External connectors, infrastructure metrics/log collection and database backups remain unconfigured and are reported as such. Review [Phase 10 documentation](docs/phase-10/phase-10-overview.md).

| Guide                                                         | Contents                                        |
| ------------------------------------------------------------- | ----------------------------------------------- |
| [Development](docs/development/README.md)                     | Cross-platform setup, configuration and checks  |
| [Architecture](docs/architecture/README.md)                   | Repository boundaries and extension points      |
| [Design system](docs/design-system/README.md)                 | Tokens, components, layouts and accessibility   |
| [API](docs/api/README.md)                                     | Endpoints, generated types and REST conventions |
| [Testing](docs/testing/README.md)                             | Test commands and manual accessibility checks   |
| [Dependencies and licences](docs/development/dependencies.md) | Version pins and licence reviews                |
| [Phase 1 requirements](docs/requirements/phase-1.md)          | Scope and traceability to the specification     |
| [Phase 2 requirements](docs/requirements/phase-2.md)          | Identity, shell, navigation, workspace and setup status |
| [Phase 3 requirements](docs/requirements/phase-3.md)          | Governed catalogue, controlled ingestion and acceptance status |
| [Phase 4 status](docs/requirements/phase-4.md)                | APP validation scope, verification evidence and pending acceptance |
| [Design and technical decisions](docs/decisions/phase-1.md)   | Foundation decisions and open product choices   |
| [Changelog](CHANGELOG.md)                                     | Release changes                                 |
