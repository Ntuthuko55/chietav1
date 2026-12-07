# System architecture

## Runtime shape

```text
Browser (React + TypeScript)
        │ authenticated HTTP / generated API types
        ▼
FastAPI modular monolith ── SQLAlchemy ── PostgreSQL
        │                         │
        ├── private catalogue file storage (local or configured S3-compatible)
        ├── configured ClamAV scanning adapter
        └── separate Phase 10 quality worker / durable job records
```

Frontend route composition is in `frontend/src/app/routes.tsx`; shared controls and design tokens are under `frontend/src/components` and `frontend/src/design`. Backend handlers, services, models and schemas are under `backend/app/modules/`, with shared configuration/security under `backend/app/core/`. OpenAPI is in `docs/api/openapi.json`; Alembic revisions are under `backend/alembic/versions/`.

The repository does not include a production deployment topology. The worker, file storage, scanner, database and external systems need environment-specific configuration and operational ownership. See `docs/architecture/README.md` for development boundaries and the Phase 10 architecture docs for governance detail.
