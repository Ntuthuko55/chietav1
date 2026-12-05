# Canonical APP data model

The Phase 4 migration adds the following working tables:

| Table | Stored content |
|---|---|
| `app_ingestion_runs` | Dataset version, checksum, mapping version, actor and data origin |
| `app_performance_records` | Indicator/programme labels, period/annual values, calculations, status, source row and origin |
| `app_source_evidence` | Original cell or worksheet evidence and transformation metadata |
| `validation_runs` | Dataset, narrative/register versions, rule snapshot, context, fingerprint, timing and summary |
| `validation_rule_results` | Per-rule status and finding count/details |
| `validation_findings` | Rule/discrepancy, severity, dimension, status, assignment and publication blocking |
| `validation_finding_evidence` | Source evidence linked to a finding |
| `validation_finding_comments` / `validation_finding_history` | Discussion and state transitions |
| `validation_exceptions` | Requested and decided rationale, actor and timestamps |
| `reconciliation_measures` / `reconciliation_decisions` | Compared values, evidence, status and Data Owner decisions |

The model reuses catalogue datasets/versions, users, roles, financial years, reporting periods, authorisations, mapping templates, audit events and notifications. Numeric values use SQL `NUMERIC(30,10)` and calculations use Python `Decimal`.

This is an initial canonical record model, not the fully normalised dimension/fact model described in the Phase 4 prompt. Programme/category/indicator labels are currently stored with each fact; effective-dated dimension tables, units and methodology registries, full source-record identifiers, narrative claim tables and a calculation-methodology version registry remain open design work. The reference dataset version is retained on validation runs. Historical runs are not overwritten.

The Alembic migration is reviewed by offline SQL rendering only; no live database migration is claimed.
