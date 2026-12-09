# Requirements traceability

This matrix traces checked-in phase requirements, the supplied client BRD (`CHIETA_Data_Lab_Client_BRD_Final (1) (1).docx`) and UI/UX specification. Both source documents are submitted for review, not signed acceptance. The 78-screen route inventory in `docs/requirements/design-specification-review.md` compares navigation and feature presence, not full visual or behavioral conformance. Traceability remains partial until CHIETA confirms the documents, prototype topic and measurable acceptance criteria.

| Source requirement | Repository location / implementation evidence | Status | Remaining evidence or action |
|---|---|---|---|
| Client BRD CBR-01 to CBR-17 and CNFR-01 to CNFR-10: authorised file-based data, analysis, real-data prototype, POPIA, accessibility, reproducibility, ownership and handover | `docs/requirements/design-specification-review.md`; Phase 1 to 10 modules and handover guides | PARTIAL | Agree client deliverables and acceptance thresholds. Real-data prototype, approved policies, UAT, training and handover sign-off require client inputs. |
| User-supplied UI/UX specification: 78 screens and 40 dashboards | `docs/requirements/design-specification-review.md`; `frontend/src/app/routes.tsx` | PARTIAL | 36 corresponding feature routes, 3 shared shell interactions and 39 screens without dedicated routes; route presence is not acceptance. Obtain decisions for proposed/open items and conduct screen-level review. |
| Phase 1: React foundation, design system, accessible documented components, shell slots, API client, CI and guides | `frontend/`, `docs/design-system/`, `.github/workflows/ci.yml`, `docs/development/`; Phase 1 report | PARTIAL | Demonstrate component-count and CI exit criteria from current CI run |
| Phase 2 A-01 identity and recovery | Identity module, login/recovery routes, OIDC hooks | PARTIAL | Production OIDC and mail configuration; validate policy |
| Phase 2 A-02 MFA | TOTP, recovery codes and remembered-device logic | IMPLEMENTED | Production secret configuration and role matrix acceptance |
| Phase 2 A-03 onboarding | Password update and versioned acknowledgements | PARTIAL | Legal-approved acknowledgement content |
| Phase 2 A-04–A-06 shell, workspace and preferences | App shell, permission-aware navigation, workspace/settings | PARTIAL | Settings coverage is incomplete against the UI/UX specification; production role assignment and delivery-provider validation remain |
| Phase 3 catalogue and governed ingestion | `backend/app/modules/catalogue`, frontend catalogue pages, migration chain | PARTIAL | Confirm approved production scanner; complete browser UAT using data-owner evidence |
| Phase 4 AC-401–433 APP processing and reconciliation | `docs/requirements/phase-4.md`, performance module, E-16/C-02/C-06 | PARTIAL | Isolated PostgreSQL synthetic journey passes; authorised real source, role UAT and client acceptance remain; see AC table in source report |
| Phase 5 AC-501–531 performance intelligence | `docs/phase-5/phase-5-acceptance-report.md`; E-01, E-07, E-20 | PARTIAL | Database/browser and business acceptance; authorised data |
| Phase 6 strategic programme dashboards | `docs/phase-6/phase-6-acceptance-report.md`; programme routes and module | PARTIAL | Runtime and business metric acceptance; source schema limitations remain |
| Phase 7 comparative/advanced analytics | `docs/phase-7/phase-7-acceptance-report.md`; E-08–E-15 | PARTIAL | Missing source fields and complete supplied acceptance brief; browser/runtime review |
| Phase 8 AC-801–824 predictive analytics | `docs/phase-8/implementation-summary.md`; predictive module/migration | PARTIAL | PostgreSQL persistence/E2E and acceptance; forecast intervals and business validation where required |
| Phase 9 strategic management | `docs/phase-9/implementation-summary.md`; E-24–E-31 and migration `c91de24b7a60` | PARTIAL | Source prompt was truncated; validate against complete approved requirements and run current migration chain on disposable PG |
| Phase 10 AC-1001–1024 governance and operations | `docs/phase-10/implementation-summary.md`; E-32–E-41 and revisions `df47a910c6b2`, `ea91bc340d72`, `a6e0b4c92f31` | PARTIAL | PG integration/CI evidence; real adapters, backup/restore, observability and approvals |
| Phase 11 final audit, UAT, deployment and handover | This document set and updated repository guides | IMPLEMENTED as documentation templates | UAT execution, target deployment configuration and stakeholder sign-off remain outstanding |

## Acceptance evidence rules

Phase reports contain the detailed AC identifiers where available. Preserve their per-criterion limitations; a phase heading or screen does not make every AC complete. For Phase 6/7, the checked-in report is the available scope source. For Phase 9, the supplied prompt record ends mid-sentence. Confirm the supplied client BRD and UI/UX PDF with CHIETA, resolve proposed and open choices, agree measurable criteria, and reconcile them before contractual acceptance.
