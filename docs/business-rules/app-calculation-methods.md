# APP calculation methods

`backend/app/modules/performance/engine/calculations.py` uses `Decimal` for numeric inputs and serialises decimal outputs as strings. It preserves a structured calculation state for missing, invalid, not-applicable, not-due, zero-denominator and unknown-method cases. It does not emit NaN or infinity.

Implemented methods include additive/sum, average, latest value, percentage and ratio-style calculation support. Both reported and calculated variance/achievement values are retained. Additive cumulative checks compare Q1 plus Q2 only for additive indicators. A zero target produces a zero-denominator state and no invented percentage.

Weighted, milestone and approved custom methodology registries, unit conversion, direction-aware status classification and the four-robot status thresholds are not approved or implemented. Obtain the CHIETA method definitions before using these measures for official reporting.
