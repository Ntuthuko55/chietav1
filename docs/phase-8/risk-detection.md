# Risk detection

Risk detection runs against persisted forecast results and stores dated alerts with the forecast-result reference, financial year, origin, reason and supporting facts.

- Performance alerts use target-comparison classifications: `at_risk` is moderate and `unlikely_to_achieve` is high.
- Data-quality alerts use the separate `data_quality` type and `insufficient_information` level for insufficient history or source validation states needing review.
- Missing or invalid data is never treated as zero or automatically described as poor performance.

The current first implementation does not claim critical-risk detection, forecast fluctuation anomalies, or report-due warnings. Those require approved thresholds, an agreed recency policy and/or validation metadata beyond the current performance record. Re-running detection creates a new dated assessment; old alerts are retained as history.
