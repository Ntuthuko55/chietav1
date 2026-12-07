# Production readiness checklist

No item is asserted complete by this template. Attach evidence and owner/date for each check.

| Gate | Required evidence | Status |
|---|---|---|
| Requirements and business acceptance | Approved BRD, reconciled AC matrix, UAT sign-off | Pending |
| Security/privacy/legal | Threat review, role matrix, privacy/legal approval, remediation record | Pending |
| Identity | Approved OIDC, MFA and recovery test, account lifecycle | Pending |
| Database | Supported PostgreSQL target, least privilege, TLS, migration rehearsal | Pending |
| File safety | Private storage controls, scanner clean/infected/outage evidence | Pending |
| Integrations | Approved specs, secret management, sandbox and sync/error evidence | Pending |
| Jobs | Managed worker deployment, retry/heartbeat alerts, capacity test | Pending |
| Observability | Central log/metrics providers, alert tests, retention and access control | Pending |
| Backup/recovery | Verified artifacts and witnessed restore meeting approved RPO/RTO | Pending |
| Performance | Agreed load profile, measured API/UI results and capacity approval | Pending |
| Release | Immutable artifact, change approval, rollback rehearsal, named on-call | Pending |
| UAT | Mandatory cases pass; critical/high defects closed or approved exception | Pending |

Readiness decision: **NOT APPROVED / NOT ASSESSED** until responsible approvers complete this checklist.
