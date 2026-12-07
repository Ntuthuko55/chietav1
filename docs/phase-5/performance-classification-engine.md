# Performance classification engine

The engine is implemented in `backend/app/modules/performance/services/intelligence.py`. It consumes Phase 4's stored calculation state and percentage; it does not recalculate an indicator achievement. A `not_due` state maps to Future target. Missing, invalid, zero-denominator and unsupported-method results remain unclassified and are reported as data concerns.

For the provisional development rules, 100% or higher maps to Achieved, positive values below 100% map to Below target, zero maps to Nil achievement, and `not_due` maps to Future target. These thresholds are development defaults only. Official thresholds, direction-aware measures, milestone definitions and methodology-specific exceptions require CHIETA decisions.

Every recalculation appends a row tied to the canonical record, dataset version, selected rule and rule-set version. Prior results are retained. Dashboard views calculate against the active rule version; draft rules do not change displayed results.
