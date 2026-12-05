# Phase 3 synthetic fixtures

These files contain fictitious aggregate values only. They contain no CHIETA source data, real people, real targets, or valid authorisation.

- `synthetic_q2_app_sample.xlsx` is a human-editable workbook for upload, worksheet selection, profiling, and mapping tests. Its columns align with the current APP development template.
- `synthetic_test_evidence_not_authorisation.pdf` is a valid PDF fixture carrying an explicit test-only watermark. It is not approval evidence.

The integration journey loads these files as multipart upload bytes and uses a scanner stub only inside the loopback, isolated-database test. This does not configure ClamAV or satisfy real-data acceptance. Keep these stable test fixtures separate from any future real Q2 workbook.
