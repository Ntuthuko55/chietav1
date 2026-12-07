# Automated processing and scheduling

Job definitions and run history are persisted. The separate governance worker supports the `quality_validation` handler, manual enqueue, interval scheduling, PostgreSQL `SKIP LOCKED` claiming, bounded retries and a heartbeat. Start it from `backend` with:

```powershell
.\venv\Scripts\python.exe -m app.modules.enterprise_governance.worker
```

The worker reads stored catalogue profiles and does not change source files. Other job types are not supported and fail with a safe error. APP processing remains synchronous as documented in the architecture guide. Run the API and worker only against a database with the Phase 10 migrations applied. CI runs the worker against an ephemeral PostgreSQL service to cover successful quality execution, failure retry and heartbeat persistence.

The existing structured JSON stdout logger is the only log output mechanism. A production process manager and log/metrics collector have not been selected or configured. Do not enable schedules in production until a durable worker deployment, idempotency, retry limits, monitoring and operational ownership have been reviewed and tested.
