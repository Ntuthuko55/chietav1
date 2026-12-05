# APP performance API

Routes are mounted below `/api/v1/performance`. They use the existing session, CSRF, permission, audit and catalogue authorisation mechanisms.

| Method and path | Purpose |
|---|---|
| `GET /datasets` | List current approved datasets visible to the actor |
| `GET /reviewers` | List active APP reviewer names for actors with assignment permission |
| `POST /dataset-versions/{id}/validate` | Process an authorised workbook and optional narrative/register versions |
| `GET /datasets/{id}/validation-runs` | List saved runs for an accessible dataset |
| `GET /datasets/{id}/readiness` | Return latest readiness or `NOT_ASSESSED` |
| `GET /validation-runs/{id}` | Read persisted summary, rules, findings, records, evidence, measures and decisions |
| `POST /validation-findings/{id}/comments` | Persist a comment |
| `PUT /validation-findings/{id}/assignment` | Assign or unassign an eligible reviewer |
| `PATCH /validation-findings/{id}/status` | Request correction or resolve with rationale |
| `POST /validation-findings/{id}/exceptions` | Request a Data Owner exception |
| `POST /validation-exceptions/{id}/decision` | Accept/reject an exception as the assigned Data Owner/delegate |
| `GET /rule-sets` | List APP validation rule-set versions and execution summaries |
| `POST /rule-sets/{rule_set_id}/versions` | Create an immutable draft version from a rule-set definition |
| `POST /rule-sets/{rule_set_id}/activate` | Activate a draft version and retire the previous active version |
| `GET /datasets/{dataset_id}/reconciliation-measures` | Filter reconciliation measures and return summaries, chart series and decision/comment history |
| `GET /datasets/{dataset_id}/reconciliation-measures/export.csv` | Export the authorized filtered reconciliation view |
| `POST /reconciliation-measures/{measure_id}/comments` | Persist a reconciliation comment |
| `POST /reconciliation-measures/{measure_id}/decision` | Record a Data Owner measure decision and rationale |
| `GET /validation-runs/{id}/export.xlsx` | Download source-grounded workbook report |
| `GET /validation-runs/{id}/export.pdf` | Download source-grounded PDF report |

Processing requires `app.ingest`, `app.validation.run`, and read permissions. Export requires validation export plus record/evidence read. Decision handlers additionally check the current dataset access and assigned-owner relationship. The API currently processes synchronously.

The validation request can attach narrative and indicator-register versions. It can also select a rule-set version and request a dry run; dry runs return a preview without persisting a run. If either required narrative or indicator-register input is absent, the run records a missing dependency and cannot be `READY`.

Rule-set version creation and activation are restricted to Data Stewards. The validation endpoint provides the C-02 dry-run path for an authorized workbook and selected rule set. The reconciliation endpoint supports summary-versus-row, narrative, combined, and current-versus-previous comparisons, with programme/status/search filters and pagination. The C-06 workspace consumes these APIs for summaries, charts, decisions, comments and CSV export. These paths are implemented locally; live PostgreSQL persistence and role-matrix journeys remain unverified. See the [generated OpenAPI schema](openapi.json).
