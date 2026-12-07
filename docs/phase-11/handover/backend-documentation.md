# Backend documentation

The backend is FastAPI with Pydantic schemas, SQLAlchemy persistence and Alembic migrations. Feature code belongs under `backend/app/modules/<feature>/`; API handlers, business services and persistence access should remain separated. Shared authentication, settings, logging and database setup are in `backend/app/core/`.

Start from `backend/app/main.py`, `docs/api/README.md`, `docs/architecture/README.md` and `docs/development/README.md`. Health endpoints report application dependencies; they do not prove production observability. The Phase 10 quality worker is started for development with `python -m app.modules.enterprise_governance.worker` from `backend`; production supervision is unconfigured.

Run backend checks using the commands in `docs/testing/README.md`. PostgreSQL integration tests migrate their target and must use an explicitly disposable database. Never expose environment values or test against a shared database.
