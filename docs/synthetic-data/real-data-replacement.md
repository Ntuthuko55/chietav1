# Replacing synthetic data with authorised sources

Do not copy official source files into the repository or `data/synthetic`. Register them through the normal catalogue upload, malware scan, mapping confirmation and Data Owner authorisation workflow. Use a production mapping template with approved field/worksheet aliases and approved purpose/sensitivity controls.

The processing route rereads the private stored file and verifies its checksum after the latest scan. It uses workbook structure and selected mappings, not a synthetic filename. Keep a distinct `data_origin`; the development `app_development` template accepts only sources explicitly marked synthetic, and mixed synthetic/non-synthetic sources are rejected.

Before official reporting, agree indicator definitions, units, aggregation methods, reporting deadlines, status thresholds, tolerance rules and narrative review rules with CHIETA. Validate actual Q2 workbook and narrative documents against the documented source-cell traceability and permission controls. AC-433 remains pending until those authorised materials are available.
