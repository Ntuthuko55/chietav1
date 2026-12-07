# Synthetic performance data

Phase 5 does not create a separate dashboard dataset or seed KPI results. It reads Phase 4 `AppPerformanceRecord` rows produced from generated workbooks and reports their persisted `data_origin`. The synthetic banner and export disclaimer are enabled only for records whose origin is `SYNTHETIC`.

Generate source workbooks with the existing `backend/app/scripts/generate_synthetic_app.py`, then use the existing catalogue authorisation, scan, mapping, ingestion and validation workflow. The generated programme names map to the four configured strategic programme summaries.

When operational and synthetic records are both visible, select one origin before aggregating. Records with `UNCLASSIFIED` origin are labelled as such and are not silently described as operational.
