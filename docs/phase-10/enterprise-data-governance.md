# Enterprise data governance

The governance dashboard reads current catalogue, ingestion-finding, governance-rule, job-history, audit and database status records. Counts are derived at request time; the UI does not contain sample operational numbers. APP validation remains in its Phase 4 workspace and is not silently combined with catalogue ingestion findings.

`GET /api/v1/governance/dashboard` requires `governance:read`. Source, runner, backup and infrastructure capabilities appear as unavailable while their providers are absent. A readiness assessment is evidence-limited and does not certify legal or production readiness.
