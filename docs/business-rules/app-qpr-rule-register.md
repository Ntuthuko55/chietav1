# APP-QPR baseline rule register

The code registry is `backend/app/modules/performance/engine/validation.py`. Rule identifiers and baseline semantics are provisional pending CHIETA approval. Each execution stores the rule list snapshot on its validation run.

| Rule | Implemented check | Scope / input note |
|---|---|---|
| R-01 | Excel error values or formulas without cached values | Row/cell; actual workbook evidence |
| R-02 | Numeric target and achievement fields | Row; invalid values are not coerced to zero |
| R-03 | Summary/detail totals and narrative-to-workbook claims | Cross-sheet and narrative evidence |
| R-04 | Additive cumulative actual against Q1 + Q2 | Additive methodology only |
| R-05 | Duplicate indicator identifiers | Workbook records |
| R-06 | Expected indicators missing from workbook | Requires selected indicator register; otherwise not applicable |
| R-07 | Submission after configured deadline | Requires a deadline and submission timestamp; otherwise not applicable |
| R-08 | Percentage unit with incompatible calculation method | Applicable only to rows with percentage units |

This registry is not yet editable in the application. Rule-set CRUD, versions, tolerance controls and rule testing require the C-02 work package. Do not claim approved status thresholds or deadlines.
