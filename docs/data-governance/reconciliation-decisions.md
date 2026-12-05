# Reconciliation decisions

Reconciliation measures preserve reported and recalculated values. An eligible Data Owner or active delegate records a decision and rationale through the performance API. Decisions are append-only rows, audit events and readiness inputs; the original workbook remains unchanged.

Accepted source A/B decisions can resolve the corresponding review requirement. `defer` or `request_correction` leaves that measure unresolved. A corrected extract must be uploaded as a new catalogue version and reprocessed; historical runs remain associated with their original version.

Current measures reconcile workbook programme summary rows to detailed indicator rows. Full cross-dataset version comparison, richer comparison types and the dedicated C-06 review interface remain pending.
