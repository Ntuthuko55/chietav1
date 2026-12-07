# Operational readiness

`GET /api/v1/administration/operational-readiness` reports the database check and explicit blocked/not-assessed results for missing job runner, integration connector, backup/restore evidence and formal approval. API, database, configured storage, scanner and worker checks are derived from their current providers. The GitHub Actions workflow includes an ephemeral PostgreSQL integration test; its result must be reviewed before this requirement is marked verified. `POST .../assess` records the assessment event and returns the current limited result.

No readiness percentage is generated. A successful API/database check alone is not production readiness, legal compliance, or organisational approval. No production worker supervisor, infrastructure metrics/log provider, database backup/restore evidence, external connector specification or formal organisational approval is currently configured.
