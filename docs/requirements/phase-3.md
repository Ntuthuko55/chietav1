# Phase 3 requirements

Phase 2 was verified complete for its local development scope before Phase 3 work began. Phase 3 adds the governed catalogue and controlled ingestion foundation described in the supplied prompt and UI/UX specification.

| Capability | Implementation | Current boundary |
| --- | --- | --- |
| Catalogue | Search, category, owner, sensitivity, quality, lifecycle, sort and pagination filters; dataset detail, schema/profile, lineage, versions and collections | Catalogue responses apply server-side authorization and validity checks; highly restricted datasets require a current purpose-matched grant |
| Reference data | Ten configured categories; approved-purpose register; APP development mapping template v2; administrator category creation permission | The only seeded approved purpose is synthetic development validation; it does not authorize operational CHIETA data |
| Upload and resume | CSV/XLSX content checks, 100 MiB maximum, 5 MiB configurable chunks, streaming assembly, SHA-256 verification, idempotency, resume, cancel and expiry cleanup | Files remain private and quarantined until the configured scanner returns clean |
| File safety and profiling | ClamAV adapter, XLSX archive limits, macro/external-link rejection, worksheet inventory, formulas/errors, schema inference and aggregate profiling | ClamAV is not configured in this environment, so uploads cannot proceed to profiling here |
| Mapping | Versioned templates, suggestions requiring human confirmation, required-field, duplicate-target and inferred-type checks | APP fields are development definitions and must be reconciled with the actual Q2 workbook during Phase 4 |
| Governance | Purpose, POPIA basis, owner, validity, uploader declaration, mandatory scanned PDF evidence, owner decisions, comments, access grants, audit and in-app notifications | Self-authorisation is disabled by default; email delivery is not configured |
| Sensitivity and treatment | Server-side suggestions, required column classification, treatment records and reusable mask/pseudonymise/generalise/drop/review functions | No analytical data-copy endpoint is exposed in Phase 3; publication and APP validation remain later-phase work |
| Storage and operations | Private local storage by default; S3-compatible adapter; cleanup command expires sessions and grants and records pending in-app reminders | S3 is optional and is not configured in this environment; schedule `python -m app.scripts.cleanup_catalogue` daily |

## Database and seeded development state

- Read-only Supabase checks on 3 December 2026 confirm `SELECT 1`, 48 public tables and Alembic revision `c0843803cce8`. API health returned 200; navigation and catalogue routes correctly returned 401 for an invalid diagnostic session.
- The reference-only seed contains ten active catalogue categories, the administrator `datasets:configure` permission, APP mapping template v2 and a generic development template. The APP template's required mapping fields are `financial_year`, `reporting_period`, `indicator_id`, `indicator_name`, `annual_target`, `period_target` and `period_actual`.
- `CHIETA_SEED_ENABLED` was restored to `false` after seeding. No synthetic user accounts were created by the Phase 3 reference-only seed.
- Use generated, clearly labelled fixtures for development and tests. Do not use synthetic records as evidence of operational APP quality or approval.

## Acceptance status

The official Phase 3 exit criterion is still **pending**. No real Q2 APP workbook was found in this checkout or the reviewed Downloads location. The checkout now contains a labelled synthetic workbook fixture and mock evidence PDF used only in the isolated local integration test; neither is real CHIETA data or operational authorisation. The prior read-only seed review found no approved operational purpose for real CHIETA data. ClamAV is not configured; the application correctly fails closed and leaves unscanned uploads quarantined. Configure an approved scanner, approve an operational purpose, and provide the real workbook before claiming the Phase 3 exit criterion is met.

The application does not publish a dataset when an owner approves it. An approved record remains a governed draft until its validation and publication rules are implemented in later phases.

## Local verification (3 December 2026)

- Backend: 28 unit tests passed; the isolated integration test skips in the default suite without its explicit database URL. Ruff check and format checks passed. The expanded synthetic journey passed separately against temporary local PostgreSQL 18, including CSRF rejection, scanner outage/quarantine/retry, mapping, owner MFA, approval permission checks, schema/access metadata, version history and collections. Its scanner responses are test stubs, not real ClamAV acceptance.
- Both Alembic migrations ran successfully on a fresh temporary database; `alembic check` found no model/schema drift. Temporary databases were stopped and removed after the checks. No Supabase records were changed.
- Frontend: 36 unit tests and all 15 serial browser/accessibility tests passed; lint, TypeScript and formatting of changed feature files passed. New coverage checks filter pagination, URL-aware keyboard tabs, access metadata and preservation of unsaved fields after evidence upload. Browser checks include the catalogue tab story at 320 px; the complete authenticated upload journey is API-tested, not yet browser-tested.
- Production and Storybook builds passed. Vite emitted upstream annotation and large-chunk warnings; Storybook also emitted upstream `eval` warnings. Python emitted upstream httpx deprecation warnings.
- The OpenAPI snapshot matches the application, and regenerated TypeScript types were unchanged. Type generation reports the existing warning about the password-reset redirect having no 2xx response.
- JavaScript and Python licence gates passed (554 frontend dependency entries and 83 installed Python distributions). npm audit reported zero known vulnerabilities. The full installed-environment Python audit found vulnerabilities in old pip/setuptools; those local tools were upgraded to pip 26.3 and setuptools 84.2.1, after which the audit reported no known vulnerabilities. Setup and CI now update these tools and audit the installed environment.
- These are local results. Remote GitHub CI was not executed; this workspace has no Git metadata. Earlier seed contents were not all reread, and no real workbook ingestion acceptance was performed.

## Repairs and remaining work from the recheck

Repaired CSV profiles with rows wider than their header, UTF-8 characters crossing validation chunks, XLSX headers following blank preambles, and the version-history API's missing serializer arguments. Catalogue filters now reset pagination; detail tabs respect URL links and keyboard navigation; access/version metadata is displayed; uploading evidence preserves unsaved form fields.

The catalogue quality profile now includes aggregate missing-value and distinct-value charts sourced from the saved profile; both charts expose accessible data tables. Catalogue row action menus remain a presentation gap. The Usage tab now states that usage tracking is unavailable; real usage data and its endpoint remain unimplemented. Much of the catalogue orchestration and database access still resides in the router and needs extraction to services/repositories to fully meet the architectural separation requirement. The missing real scanner setup, row action menus and pending operational acceptance above mean Phase 3 is not yet fully complete.
