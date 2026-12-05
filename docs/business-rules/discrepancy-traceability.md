# Discrepancy traceability

The generated Q2 workbook and narrative contain controlled source-level errors. The evaluator discovers categories from cell and paragraph content; the generator does not save precomputed findings. The unit test checks the complete category set and the clean-control run checks that no discrepancy category is emitted.

| ID | Synthetic source evidence | Rule | Test |
|---|---|---|---|
| D-01 | Programme worksheet formula-audit error cell | R-01 | `test_synthetic_app_clean_discrepant_and_corrected_source_runs` |
| D-02 | Programme worksheet formula-audit error cell | R-01 | same |
| D-03 | Programme worksheet formula-audit error cell | R-01 | same |
| D-04 | Target value with non-numeric text | R-02 | same |
| D-05 | Dashboard Summary baseline total | R-03 | same |
| D-06 | Dashboard Summary cumulative total | R-03 | same |
| D-07 | Dashboard Summary indicator count | R-03 | same |
| D-08 | Narrative status claim and workbook row | R-03 | same |
| D-09 | Narrative ahead count and workbook statuses | R-03 | same |
| D-10 | Q1/Q2/cumulative source cells | R-04 | same |
| D-11 | Narrative financial-year paragraph | R-03 | same |
| D-12 | Conflicting narrative status-definition paragraphs | R-03 | same |

Tested result: all D-01 through D-12 are found in the generated Q2 pair; the clean pair returns zero findings; a corrected copy returns zero findings. Real-data result: pending authorised CHIETA source documents.
