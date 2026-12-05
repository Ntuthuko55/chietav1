# Synthetic APP source schema

Run `backend/.venv/Scripts/python.exe -m app.scripts.generate_synthetic_app --indicator-count 58 --seed 20261203` from `backend` to regenerate local fixtures. Output is under the ignored `data/synthetic/` directory and includes a checksum manifest. The default generator emits 23 files.

Workbooks contain a `Dashboard Summary`, four programme worksheets, a source-metadata worksheet, indicator IDs/descriptions, annual and quarterly targets/actuals, cumulative actuals, baseline, reported variance/achievement/status, calculation method and a formula-audit field. Reference files include an indicator register, quarterly targets and a data dictionary. Four quarter-specific DOCX narratives include deterministic claims and synthetic origin text.

The validation directory contains a clean workbook/narrative pair and variants for invalid numeric values, duplicates, missing indicators and layout changes. The Q2 application workbook/narrative contain the twelve controlled discrepancy cases. Every generated file and record is marked `SYNTHETIC`; these are development fixtures, not CHIETA source data.
