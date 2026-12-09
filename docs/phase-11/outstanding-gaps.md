# Outstanding gaps and decisions

| Gap | Impact | Owner needed | Closure evidence |
|---|---|---|---|
| Supplied client BRD and UI/UX PDF remain submitted for review; proposed screens and unresolved acceptance thresholds are not signed off; Phase 9 source prompt is truncated | Contractual scope, prototype topic and measurable acceptance criteria still need agreement | Product/business owner | Confirm the supplied BRD and UI decisions, agree thresholds and prototype topic, and reconcile traceability; see `../requirements/design-specification-review.md` |
| Shared/production database migration, backup and restore have not been verified; isolated full-chain test passed | Production persistence and recovery readiness remain unverified; no migration was applied to the configured shared database | Database/operations owner | Approved non-production migration plan, backup evidence and a recorded restore drill |
| 39 screens in the supplied UI/UX PDF have no dedicated route | Their screen workflows cannot be accepted in the current application | Product owner and engineering | Prioritized scope, approved open decisions, implemented routes and screen-level acceptance evidence; see `../requirements/design-specification-review.md` |
| Full browser journeys and role/access matrix not executed | UI-to-API behavior and denial boundaries not fully accepted | QA/security | Passing CI and recorded UAT for each role |
| Local ClamAV answers PING; production scanner assignment and infected-file handling are not verified | Production malware scanning and its UAT evidence remain open | Operations/security | Confirm approved scanner endpoint; record clean and infected test evidence |
| External source adapters are unavailable | Source test/sync cannot exchange data | Data integration owner | Approved system spec, credentials via secret manager, adapter tests and sync evidence |
| Quality rules execute against stored column profiles; raw-value/reference/period rules incomplete | Some requested quality conditions cannot be evaluated | Data governance owner | Approved rule catalogue and implementation evidence |
| Original catalogue finding workflow and data-quality operational ownership need UAT | Triage lifecycle may not match business practice | Data owner | UAT workflow acceptance and role permissions |
| No database backup provider, artifact verification or restore evidence | Recovery objectives cannot be evidenced | DBA/operations | Scheduled backup, integrity evidence, timed restore drill and sign-off |
| No production worker process manager/deployment | Durable jobs have no managed production runtime | Platform operations | Approved deployment and monitored worker process |
| No infrastructure metrics or centralized log provider | Operational monitoring is limited to app health/stdout | Platform operations | Provider config, alert tests, retention and access controls |
| Security, privacy, legal and production reviews not signed | No production authorization | Named organisational approvers | Dated approval records and remediation disposition |
| Business definitions/thresholds and authorised operational dataset absent for several analytics | Metrics and classifications cannot be finally accepted | CHIETA business/data owners | Approved definitions, source fields and controlled acceptance dataset |

Do not close a row by inference from code presence or a successful unit test. Assign a named owner and attach dated evidence when available.
