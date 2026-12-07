# Phase 7 architecture

## Screens and routes

- E-08 `/performance/indicators/:indicatorId`
- E-09 `/performance/comparisons/quarterly`
- E-10 `/performance/reports/six-monthly`
- E-11 `/performance/annual-progress`
- E-12 `/performance/ahead-of-schedule`
- E-13 `/performance/upcoming-readiness`
- E-14 `/performance/variance`
- E-15 `/performance/high-achievement`

The new `advanced_analytics_api.py` reads through Phase 5's authorized `_rows` helper, applies Phase 5 classification via `row_view`, and keeps reporting logic in a shared selection layer. It adds no tables and no migration. Indicator drill-down includes saved classification history, validation findings, and evidence references when the actor has the existing evidence grant. Exports use backend records, include the synthetic-data label, and pass text through the existing spreadsheet formula-safety helper.

## Data and metric boundaries

The attachment received with this request ends mid-sentence in the E-09 comparison explanation. It contains the screen inventory, shared architecture and definitions requirements, the detailed E-08 requirements, and E-09 through its first comparison-summary bullets. It has no detailed E-10–E-15 acceptance text. Those screens therefore follow their names and the visible shared requirements only; no extra business rules are claimed. See [metric definitions](metric-definitions.md).

The canonical schema has period target/actual, cumulative actual, annual target, method, calculation status and classification history. It does not have cumulative target, future target schedule, owner, approved indicator direction, or financial-period date boundaries. Six-monthly reports display only explicitly persisted six-month or half-year records. Ahead-of-schedule uses the active `achieved` label and is described as above-current-period target, not a forecast. Upcoming readiness is labelled as a reporting/annual-progress proxy. Additive-only rules guard annual progress.

Every query uses the same data-origin and dataset-version controls as Phase 5. Mixed origins still require an explicit origin. View and export operations emit audit events through the existing audit service. Export requires `app.validation.export`; source evidence remains guarded by `app.evidence.read`.
