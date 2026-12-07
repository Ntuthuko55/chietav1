# Phase 7 metric definitions

These definitions apply to Phase 7 screens. They reuse canonical Phase 4 records and Phase 5 `row_view` classifications. No new thresholds are introduced.

| Metric | Source and calculation | Missing / not due / comparison rule |
|---|---|---|
| Indicators reported | Selected canonical records whose calculation state is `valid` | Missing and invalid are counted separately, not treated as zero |
| Meeting target | Active Phase 5 classification is `achieved` | Other labels are not reinterpreted with a new percentage boundary |
| Below target | Active classification is `below-target` or `nil-achievement` | Invalid, missing, and not-due remain distinct |
| Quarterly improvement / decline | Compare calculated achievement for the same indicator in two selected persisted quarters, with matching unit and calculation method; favorable direction uses the Phase 5 lower-method hint | Incomplete values are insufficient; mismatched methods/units are incomparable |
| Six-monthly result | Read records explicitly labelled six-monthly or half-year | Quarterly values are never added together to fabricate half-year values |
| Annual target progress | For `sum` / `additive` methods only, cumulative actual divided by non-zero annual target | The schema has no cumulative target field; non-additive methods and missing values are unavailable |
| Ahead of schedule | Current period record classified `achieved` by Phase 5 | Described as above the current period target; no forecast schedule exists |
| Upcoming target readiness | Reporting state plus additive current cumulative actual compared with annual target | Proxy only: no upcoming target schedule or due-date registry is persisted |
| Variance | Existing Phase 4 period actual minus period target | Missing target/actual yields no variance |
| High achievement | Active Phase 5 `achieved` classification | Uses the current configured rule set; provisional rules remain marked provisional |
| Indicator trend | Persisted results for one indicator across periods | Only unit/method comparable points are described; no trend is invented when history is absent |

No organisation-wide average or cross-unit sum is produced. Owner, approved direction registry, cumulative target, and dates are not available in the current canonical APP record model.
