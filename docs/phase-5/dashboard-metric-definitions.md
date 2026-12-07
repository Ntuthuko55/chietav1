# Dashboard metric definitions

The same backend aggregation service supplies E-01 and E-07 classifications and counts. Filters apply to the canonical APP records visible to the current user.

| Metric | Definition |
|---|---|
| Total indicators | Distinct indicator IDs after dataset/year/period filters |
| Valid reported | Filtered indicator rows with a persisted achievement percentage |
| Meeting target | Achievement percentage at least 100; provisional higher-is-better interpretation |
| Below target | Achievement percentage below 100 and available |
| Ahead of schedule | Achievement percentage greater than 100 |
| Data quality concerns | Distinct indicators with invalid/missing/zero-denominator/unknown method or unresolved validation findings |
| Reporting readiness | Worst latest persisted Phase 4 readiness across selected dataset versions |
| Overall achievement | Not comparable; no cross-unit or cross-method percentage is calculated |
| Programme target/actual | Additive rows only and grouped by unit; unavailable combinations are not displayed as totals |
| Trend | Per-indicator achievement series only where at least two periods share unit and calculation method |

Missing and not-due values are not treated as zero. Variance uses the Phase 4 stored calculation; when unavailable, the service derives actual minus target only where both values exist. Period target/actual values are not relabelled cumulative totals.
