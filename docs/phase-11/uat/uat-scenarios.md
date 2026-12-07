# UAT scenarios

Use only approved synthetic or authorised data in a non-production environment. Scenario completion must be evidenced in the results template.

| ID | Scenario | Roles | Expected outcome |
|---|---|---|---|
| UAT-01 | Sign in, complete required MFA/onboarding, sign out and verify session expiry | User, administrator | Required steps enforced; protected resources deny unauthenticated access |
| UAT-02 | Upload an approved workbook and evidence PDF through scan, mapping, review and owner submission | Uploader, Data Owner | File remains private; only clean scan proceeds; draft and review request are visible to authorized roles |
| UAT-03 | Reject or quarantine an infected/unscannable upload | Uploader | Fail closed; no profiling/publication; status and audit evidence are clear |
| UAT-04 | Data Owner reviews request and grants/denies with rationale | Data Owner, uploader | Decision follows permission and audit rules; uploader sees allowed status only |
| UAT-05 | Run APP validation, inspect source evidence, assign/resolve a finding and export report | Performance Officer, reviewer | Results derive from persisted run; evidence and history preserved; export matches filters |
| UAT-06 | Review organisational, programme and comparative dashboards | Performance Officer, executive | Values match approved definitions and source records; unavailable dimensions are labelled |
| UAT-07 | Create forecast/scenario and review risk/insight outputs | Analyst, reviewer | Estimates remain distinct from actuals/targets; assumptions and source lineage are visible |
| UAT-08 | Create/manage intervention, corrective action, plan, decision and escalation | Manager, accountable owner | Allowed transitions, assignments, history and audit are correct |
| UAT-09 | Create quality rule/run, assign issue, resolve it and review audit | Data steward, administrator | Only supported rule types execute; issue provenance and access boundaries hold |
| UAT-10 | Review integration, worker, system health, backup and readiness views | Administrator, operations | Unconfigured services are explicitly unavailable; no false healthy/backup claims |
| UAT-11 | Attempt cross-role and cross-dataset access to restricted records | Each role | Server denies unauthorized reads/mutations and writes auditable events where configured |
| UAT-12 | Validate recovery using a verified backup in an isolated target | Operations, DBA | Restore meets approved RPO/RTO and application consistency checks |
