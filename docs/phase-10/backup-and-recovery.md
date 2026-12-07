# Backup and recovery

No database backup service, backup artifact store, RTO/RPO policy or restore-test record is configured by this application. Existing local/S3-compatible catalogue storage stores uploaded files; it is not treated as a database backup provider. The backup screen therefore reports `not_configured`, and recovery readiness reports missing provider and restore evidence. No destructive restore operation is offered.

Before production, the database/storage owners must document backup scope, encryption, retention, access, recovery objectives and a tested restoration procedure. Evidence should come from the approved backup provider.
