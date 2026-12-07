# Rollback procedure

No production release target or rollback has been exercised. Select a release-specific strategy with the DBA and operations owner before deployment.

1. Stop promotion and preserve logs, release ID, current Alembic revision and incident timeline.
2. Assess whether the application binary can be rolled back without schema downgrade. Prefer a reviewed forward fix for destructive/incompatible schema changes.
3. If database restore is proposed, use the approved recovery guide and isolated rehearsal; confirm data-loss window with the business owner.
4. Revert the application artifact only after API/schema compatibility is confirmed. Do not run `alembic downgrade` against a shared/production database without DBA-approved, tested instructions.
5. Verify health, authentication, authorization, critical read/write workflows and job processing; communicate disposition through the release process.
6. Record approvers, commands/artifacts, timestamps, resulting database revision and evidence.

The release owner must fill in exact target-specific commands and recovery contacts before calling a deployment rollback-ready.
