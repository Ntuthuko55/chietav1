# Phase 5 acceptance report

Status reflects repository implementation and verification performed for this change; it is not client acceptance.

| AC | Status | Evidence / boundary |
|---|---|---|
| AC-501 | Partial | Backend suite (39 passed, one PostgreSQL integration test skipped), frontend typecheck/lint/build and changed-module Ruff passed; Vitest and database integration remain unverified |
| AC-502 | Partial | E-01 route, API aggregation, charts and exports added; live database/browser journey pending |
| AC-503 | Partial | E-07 filters, pagination, details and exports added; browser/export integration pending |
| AC-504 | Partial | E-20 versioning, test and approval workflow added; live role matrix pending |
| AC-505 | Partial | API reads PostgreSQL canonical records; no live database execution performed |
| AC-506 | Partial | Four names and programme grouping supported; ingestion across all four not reverified |
| AC-507–510 | Partial | Filters and programme summaries implemented; live data verification pending |
| AC-511 | Partial | Unit-aware additive target/actual comparisons implemented; live data pending |
| AC-512 | Partial | Comparable per-indicator trends only; historical source availability pending |
| AC-513–515 | Partial | Scorecard, detail and protected evidence-reference API implemented; browser journey pending |
| AC-516–522 | Partial | Provisional rules, immutable versions, isolated test, approval and append-only history implemented; direction registry and live workflow pending |
| AC-523–524 | Partial | XLSX/PDF endpoint code added; download/rendering and formula-safety review pending |
| AC-525–526 | Partial | Audit events and server permissions wired; database persistence/role matrix pending |
| AC-527–528 | Partial | Synthetic origin banner/export labels and backend-derived metrics implemented; live data check pending |
| AC-529 | Partial | New service tests and backend unit suite pass; frontend unit tests and live integration remain unverified |
| AC-530 | Pending | Synthetic API and browser journey not run |
| AC-531 | Pending external data | Authorized CHIETA dataset and business-rule acceptance remain required |

Outstanding schema/product decisions include cumulative-target provenance, indicator direction, provisional threshold approval, and the real data owner field.
