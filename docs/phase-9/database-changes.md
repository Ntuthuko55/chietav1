# Phase 9 database changes

Alembic revision `c91de24b7a60` follows Phase 8 revision `8a2f1c7e4b90`. It creates persistence for:

- Strategic management options.
- Interventions, milestones and append-only progress updates.
- Corrective actions and action review/reassignment events.
- Performance improvement plans, milestone tracking and review/status history.
- Responsibility assignments and assignment history.
- Management decisions and their lifecycle history.
- Performance escalations and their event history.
- Intervention effectiveness assessments.

Relationships use existing users, forecast results and risk alerts where available. Status/deadline and parent/history indexes support the list and oversight queries. The revision seeds the proposed configurable option values and strategic permission grants.

## Apply to a database

From `backend` with the project's virtual environment active, inspect the target first:

```powershell
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic current
```

The Phase 9 revision was applied to Supabase on 7 December 2026. `alembic current` returned `c91de24b7a60 (head)`, and a read-only PostgreSQL catalog query confirmed all 11 Phase 9 tables. For another database, first confirm `backend/.env` points to the intended target and that a backup/restore path is available, then use the commands above. Offline SQL generation verifies migration output without changing a database.
