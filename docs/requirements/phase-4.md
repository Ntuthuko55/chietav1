# Phase 4 status: APP ingestion, validation and reconciliation

This page distinguishes technical work present in the repository from checks that need a live PostgreSQL environment, unimplemented interfaces, and official client acceptance. It does not treat the attached Phase 4 prompt as proof that an acceptance criterion has passed.

## Implemented and verified locally

- Reproducible synthetic data generator: 58-indicator Q1-Q4 and annual workbooks, register and target references, DOCX narratives, manifest, clean control and controlled discrepancy variants.
- Configurable APP workbook extraction, deterministic DOCX claim extraction, source-cell evidence, Decimal calculations and eight baseline rule results.
- All twelve controlled discrepancy categories are discovered from the generated Q2 workbook and narrative. The clean pair produces no discrepancy findings. A correction test repairs the source values and produces a clean result.
- SQLAlchemy models and an Alembic migration for ingestion runs, canonical records, evidence, validation runs, findings, rule results, comments, history, exceptions and reconciliation measures/decisions.
- Secured `/api/v1/performance/*` API routes for authorised source processing, history/results, comments, assignment, status changes, exceptions, Data Owner decisions, readiness and XLSX/PDF export.
- E-16 performance validation page, dynamic KPI cards and charts, evidence, saved runs, finding actions and exports.
- Versioned database-backed `APP-QPR` rule sets, immutable draft creation, activation, validation-run snapshots, numeric tolerance evaluation, and a no-persistence dry-run path for C-02.
- C-02 Validation Rules page with role-aware editing/testing, version and execution summaries, protected mandatory rules, and per-rule result details.
- C-06 reconciliation API and workspace with comparison modes, filters/pagination, API-derived charts, Source A/B/C evidence, comments, governed decisions and filtered CSV export.
- Report generation includes data origin, provenance, findings, dimensions, reconciliation, exceptions and dependencies. Workbook cells are guarded against formula injection.

## Verification boundaries

- The migration rendered successfully with Alembic `--sql`; it has **not** been applied to Supabase or another PostgreSQL server in this verification.
- Backend tests exercise generated workbook/narrative parsing, all twelve categories, source correction, calculations, model metadata, C-02 rule-set/version behavior, and report/readiness services. The PostgreSQL integration journey is skipped unless `CHIETA_INTEGRATION_DATABASE_URL` points to an isolated local test database; no API flow was exercised against live PostgreSQL.
- Frontend unit tests cover the E-16 run interaction and the C-02/C-06 pages. No Playwright end-to-end upload journey, live role matrix, live scan or real catalogue upload was run.
- A measured local parser/evaluator pass took 3.037 seconds for the clean 58-indicator pair and 3.138 seconds for the discrepancy pair in this environment. This is not a PostgreSQL or full HTTP pipeline benchmark.

## Acceptance trace

| AC | Current evidence | State |
|---|---|---|
| AC-401 | Full backend/frontend unit suites pass; no full live runtime journey | Partial |
| AC-402 | Generator created 23 synthetic files under `data/synthetic` | Verified locally |
| AC-403 | Four quarterly DOCX narratives generated | Verified locally |
| AC-404 | PostgreSQL migration rendered offline; no live migration execution | Pending live DB |
| AC-405 | Mapping configuration and extraction code implemented; no catalogue DB journey | Partial |
| AC-406 | Actual generated XLSX/DOCX parsed by engine tests | Verified locally |
| AC-407 | Persistence models and migration exist; no live database insert/read journey | Partial |
| AC-408 | Parser test reads 58 dynamically from source and supports variable count | Verified locally |
| AC-409 | Tests verify actual worksheet and cell addresses | Verified locally |
| AC-410 | Decimal and zero/missing denominator calculations tested | Verified locally |
| AC-411 | DOCX claims used in Q2 discrepancy detection | Verified locally |
| AC-412 | Eight rule definitions/results emitted; some rules are marked not applicable when inputs are absent | Partial |
| AC-413 | Tests detect D-01 through D-12 from source files | Verified locally |
| AC-414 | Clean control pair returns zero findings | Verified locally |
| AC-415 | Rule-set versions, draft/activation flow, run snapshots and dry-run behavior are implemented and unit-tested; live database persistence is not exercised | Partial |
| AC-416 | C-02 page and rule-set APIs support role-aware editing, protected mandatory rules and workbook dry runs; no browser/live database journey | Partial |
| AC-417 | C-06 workspace supports comparisons, filters, charts, evidence, comments, decisions and CSV export; no live database/role-matrix journey | Partial |
| AC-418 | E-16 route, selection, saved results and UI test exist | Partial |
| AC-419 | Assignment API and E-16 reviewer control are implemented; live persistence not exercised | Partial |
| AC-420 | Comment endpoint and UI are implemented; live persistence not exercised | Partial |
| AC-421 | Data Owner decision endpoint and UI are implemented; live persistence not exercised | Partial |
| AC-422 | Exception request/decision endpoints and UI are implemented; live persistence not exercised | Partial |
| AC-423 | Readiness service considers findings, required sources, exceptions and measures; API flow not DB-tested | Partial |
| AC-424 | Test corrects the discrepant workbook and reevaluates to zero findings; no new catalogue version journey | Partial |
| AC-425 | Schema retains run history; live historical query not exercised | Partial |
| AC-426 | XLSX/PDF services tested for output content and formula safety | Verified locally |
| AC-427 | Audit event calls are wired; persistence not integration-tested | Partial |
| AC-428 | Finding notifications are wired; delivery/preferences not integration-tested | Partial |
| AC-429 | Current authorisation/scan checks and permissions are enforced in route code; permission matrix not integration-tested | Partial |
| AC-430 | Generator, records, findings, readiness, UI and report labels carry synthetic origin | Verified locally |
| AC-431 | KPI/chart values are derived from API run results; fixture values occur only in tests/stories | Verified by code review |
| AC-432 | 36 backend tests pass, one isolated-PostgreSQL integration test is skipped; 40 frontend tests pass. Live DB/browser integration suite not run | Partial |
| AC-433 | Authorised CHIETA Q2 sources are not available | Pending external data |

## Still required for technical completion

Run the PostgreSQL migration and persistence tests on an isolated approved database; complete accessibility and browser checks; verify Data Owner, notification, audit and corrected-version workflows end to end; then record the remaining business-rule decisions with CHIETA. AC-433 remains pending until authorised real Q2 materials are supplied.
