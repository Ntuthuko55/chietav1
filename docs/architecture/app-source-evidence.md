# APP source evidence

Workbook evidence records the actual filename, checksum, worksheet name/index, cell address, row and column, original value/formula, parsed value, transformation and mapping-template version. Formula and cached-value reads use separate OpenPyXL workbook views. Evidence is retained alongside the canonical row when a source field maps to a record; summary and document evidence can exist without a canonical record link.

DOCX evidence retains paragraph or table-row references and original text. PDF extraction and page-number evidence are not implemented. The E-16 detail view displays the source excerpt and location; direct download/controlled workbook preview is not yet available in this feature.

The API rechecks dataset authorization, version checksum and malware-scan status before processing. Read/export endpoints enforce the caller's dataset access. A future evidence drawer should preserve these checks and avoid embedding restricted source values in notifications.
