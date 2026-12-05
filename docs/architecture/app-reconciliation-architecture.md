# APP reconciliation architecture

The current engine derives programme-level measures by comparing reported dashboard summary values with sums/counts from extracted indicator rows. It also compares narrative status, financial year and ahead-count claims with workbook records and reports those disagreements as validation findings. It preserves both source and recalculated values.

Each persisted reconciliation measure has source values, a difference, a status, source evidence and data origin. A Data Owner or active delegate can record a decision with a rationale. The decision is append-only and readiness is refreshed; accepting one source does not overwrite the workbook.

The E-16 page continues to show reconciliation findings with its validation run. The C-06 reconciliation workspace provides filters and paginated measures, API-derived summaries and chart series, Source A/B/C values where supplied, units, evidence, owner, comments and decision history. Comparison modes cover summary-versus-row, narrative, combined summary/narrative, and current-versus-previous results. Current-versus-previous uses the latest earlier run from a different dataset version and compares recalculated values by measure and programme. Authorized users can export the filtered view as CSV; formula-like cell values are guarded. Comments and decisions are persisted through separate endpoints, and a decision requires the assigned Data Owner or active delegate plus a rationale.

The workspace and API are implemented locally. PostgreSQL persistence, role-matrix behavior and a browser-level workflow have not been verified against a live database. The generated measures and charts remain dependent on the available catalogue data; this feature does not create real CHIETA source data.

See [decision governance](../data-governance/reconciliation-decisions.md) and [Phase 4 status](../requirements/phase-4.md).
