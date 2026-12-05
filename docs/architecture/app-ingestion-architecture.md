# APP ingestion architecture

APP processing extends the existing catalogue rather than introducing a separate upload system. A run is accepted only for an active, currently authorised dataset version with an attached private file, matching stored checksum, latest passed malware scan, selected worksheets and a current APP mapping template.

`backend/app/modules/performance/services/app_ingestion_service.py` combines the configurable template aliases and worksheet selection with the workbook parser, optional DOCX parser, calculation engine and validation engine. The API persists run metadata, canonical records, source evidence, findings, rule results and reconciliation measures in one SQLAlchemy transaction. The work is synchronous in this iteration; it is not a background job.

The parser uses workbook headers and configured worksheet names instead of a synthetic filename. It keeps formulas as text, reads cached values separately, records Excel errors and emits layout issues when expected fields or selected sheets cannot be mapped. It does not execute formulas or macros.

Synthetic inputs are explicitly labelled. The development APP mapping requires the workbook and every attached narrative/register to identify as synthetic. A run containing both synthetic and unclassified/operational material is rejected. Real-data intake must use a governed production mapping and the normal catalogue approval workflow.

See [canonical data model](../database/canonical-app-data-model.md), [source evidence](app-source-evidence.md), and [Phase 4 status](../requirements/phase-4.md) for current limitations.
