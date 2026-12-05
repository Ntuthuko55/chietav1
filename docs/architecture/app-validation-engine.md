# APP validation engine

`backend/app/modules/performance/engine/validation.py` evaluates declarative baseline definitions from `BASELINE_RULES`. It detects workbook formula errors, invalid numeric values, summary/detail mismatches, additive cumulative mismatches, duplicate and missing indicators, configured deadline violations, percentage-unit methodology mismatches, and DOCX/workbook claim conflicts. The engine returns eight per-rule results; rules whose required input is absent are marked `not_applicable` rather than counted as passing.

Findings are derived from parsed content. Each includes rule and discrepancy identifiers, severity, quality dimension, source evidence, recommended action, publication-blocking flag and data origin. The API persists the selected rule-set version, a fingerprinted rule snapshot and findings under each saved validation run. Comments and status changes append history records.

The migration seeds the eight-rule `APP-QPR` baseline as an active database-backed rule set. Data Stewards can create immutable draft versions, edit the supported rule metadata and numeric tolerances, and activate a draft; activation records an effective timestamp and retires the prior active version. Validation runs select the active version by default or a selected version for preview. A dry run evaluates an authorized workbook without saving a run. Analysts can read and test rules but cannot create or activate versions. The C-02 page exposes versions, applicability, execution summaries, per-rule results, editing and dry-run controls.

Rule behavior is selected from fixed evaluator identifiers in application code. User input cannot introduce executable Python, SQL or JavaScript expressions. A live database migration and persisted API journey are still required to verify this workflow against PostgreSQL.

See [rule register](../business-rules/app-qpr-rule-register.md), [discrepancy traceability](../business-rules/discrepancy-traceability.md), and [Phase 4 status](../requirements/phase-4.md).
