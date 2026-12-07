# User acceptance test plan

## Purpose

Confirm approved business workflows, access boundaries and user-visible results against an isolated test deployment. This plan is not evidence that UAT has occurred.

## Entry criteria

- Approved requirements, role/permission matrix, metric definitions and test dataset are available.
- Isolated PostgreSQL database is migrated to the reviewed head; backups/snapshots allow reset.
- Scanner is healthy for upload cases; external adapters are either configured with approved sandbox systems or clearly excluded.
- Test accounts exist for each role without shared passwords; audit and notification behavior is enabled.
- Build, backend/frontend unit tests and PostgreSQL integration checks pass for the candidate release.

## Execution and exit

Record actual build/commit, environment, tester, date, evidence and result per case in `uat-results-template.md`. Log defects in `uat-defect-register.md`. Exit requires all mandatory cases passed or an explicitly approved exception, no open critical/high defects, and signed business, data-owner, security and operations approvals. No exit status is pre-filled.

## Roles

Product owner: confirms business outcomes. Data Owner: confirms source authorization and owner decisions. Test lead: controls cases/evidence. Security/privacy: reviews access and sensitive-data handling. Operations: confirms deployment, backup and monitoring. Record actual names and dates at execution.
