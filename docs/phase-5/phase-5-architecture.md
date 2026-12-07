# Phase 5 architecture

## Data path

Phase 5 reads `AppPerformanceRecord` rows created by the existing Phase 4 ingestion route. The intelligence API joins each row to its ingestion run, dataset and dataset version; it rechecks active catalogue authorisation and the caller's dataset or performance permission. Archived or unauthorised datasets are excluded. Highly restricted sources retain the stricter Phase 4 grant check.

`services/intelligence.py` owns shared classification and aggregation. `intelligence_api.py` owns query parsing, permission checks, audit events and HTTP responses. React screens use the existing identity-aware transport, TanStack Query and ECharts. There is no dashboard fixture store.

## Persistence

Migration `f2a4b6201d13` adds:

- `performance_rule_sets`: immutable version metadata, workflow status and provisional flag.
- `performance_classification_rules`: four robot rules per version.
- `performance_classification_history`: append-only classification results tied to canonical records, dataset versions and rule versions.

The migration creates a version 1 provisional development ruleset using the four design-system labels. Applying this migration does not assert CHIETA approval.

## Current limits

Phase 4 canonical records do not contain an approved indicator-direction registry or cumulative target. The UI shows cumulative actuals but leaves cumulative target unavailable. The classification direction editor is present, but imported record direction is not available consistently; classification thresholds therefore remain provisional. Overall achievement is labelled non-comparable instead of summing mixed units or methodologies. Current reporting readiness comes from the latest persisted Phase 4 validation run for each selected dataset version.

No dashboard snapshot table is needed: the overview is calculated from persisted canonical rows on request. Detailed source-file download remains governed by the catalogue; the scorecard exposes protected cell references only to callers with `app.evidence.read`.
