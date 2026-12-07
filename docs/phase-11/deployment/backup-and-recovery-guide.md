# Backup and recovery guide

## Present capability

The application supports private local or S3-compatible catalogue file storage. This is not a database backup system. No database backup provider, verified backup artifact or restore exercise is evidenced. The governance readiness view must not be interpreted as proof of recovery capability.

## Required operating procedure (to configure and approve)

1. DBA defines RPO/RTO, retention, encryption, access, off-site/region policy and legal retention requirements.
2. Configure database-consistent backups using the approved PostgreSQL/provider mechanism; protect encryption keys separately.
3. Monitor job completion and artifact metadata; periodically verify checksum/readability and restore to an isolated account/project.
4. Validate Alembic revision, row counts/invariants, application startup and access controls after restore.
5. Record duration, gaps, errors, evidence location and corrective actions; prohibit production use until the drill meets approved objectives.

This guide is a control plan, not a claim that backups currently run. Store recovery artifacts and evidence only in approved restricted storage.
