# Synthetic discrepancy generation

The generator uses a reproducible seed and configurable indicator count. It alters source workbook cells and narrative paragraphs for the Q2 discrepancy scenario, then writes an independent clean control pair. The evaluator receives only the workbook, narrative, indicator register and reporting context; it does not read generator scenario IDs.

The discrepancy unit test asserts the emitted D-01..D-12 categories, checks actual source coordinates, evaluates the clean pair, then repairs a copy of the discrepant workbook and reruns validation. This is an engine-level test. Upload, security scan, database persistence and browser acceptance remain unverified in the live application.
