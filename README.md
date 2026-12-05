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

## Project guides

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
