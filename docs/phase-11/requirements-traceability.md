# Requirements traceability

This matrix traces the checked-in requirements and phase acceptance reports. The original business requirements and UI/UX specification are referenced by Phase 1 but not included in the checkout. Consequently, this is repository-level traceability, not a claim that every original CHIETA requirement has been captured.

| Source requirement | Repository location / implementation evidence | Status | Remaining evidence or action |
|---|---|---|---|
| Phase 1: React foundation, design system, accessible documented components, shell slots, API client, CI and guides | `frontend/`, `docs/design-system/`, `.github/workflows/ci.yml`, `docs/development/`; Phase 1 report | PARTIAL | Obtain original design specification; demonstrate component-count and CI exit criteria from current CI run |
| Phase 2 A-01 identity and recovery | Identity module, login/recovery routes, OIDC hooks | PARTIAL | Production OIDC and mail configuration; validate policy |
| Phase 2 A-02 MFA | TOTP, recovery codes and remembered-device logic | IMPLEMENTED | Production secret configuration and role matrix acceptance |
| Phase 2 A-03 onboarding | Password update and versioned acknowledgements | PARTIAL | Legal-approved acknowledgement content |
| Phase 2 A-04–A-06 shell, workspace and preferences | App shell, permission-aware navigation, workspace/settings | PARTIAL | Production role assignment and delivery-provider validation |
| Phase 3 catalogue and governed ingestion | `backend/app/modules/catalogue`, frontend catalogue pages, migration chain | PARTIAL | Scanner and approved operational purpose/data; full browser upload flow |
| Phase 4 AC-401–433 APP processing and reconciliation | `docs/requirements/phase-4.md`, performance module, E-16/C-02/C-06 | PARTIAL | Isolated PostgreSQL journey and authorised real source acceptance; see AC table in source report |
| Phase 5 AC-501–531 performance intelligence | `docs/phase-5/phase-5-acceptance-report.md`; E-01, E-07, E-20 | PARTIAL | Database/browser and business acceptance; authorised data |
| Phase 6 strategic programme dashboards | `docs/phase-6/phase-6-acceptance-report.md`; programme routes and module | PARTIAL | Runtime and business metric acceptance; source schema limitations remain |
| Phase 7 comparative/advanced analytics | `docs/phase-7/phase-7-acceptance-report.md`; E-08–E-15 | PARTIAL | Missing source fields and complete supplied acceptance brief; browser/runtime review |
| Phase 8 AC-801–824 predictive analytics | `docs/phase-8/implementation-summary.md`; predictive module/migration | PARTIAL | PostgreSQL persistence/E2E and acceptance; forecast intervals and business validation where required |
| Phase 9 strategic management | `docs/phase-9/implementation-summary.md`; E-24–E-31 and migration `c91de24b7a60` | PARTIAL | Source prompt was truncated; validate against complete approved requirements and run current migration chain on disposable PG |
| Phase 10 AC-1001–1024 governance and operations | `docs/phase-10/implementation-summary.md`; E-32–E-41 and revisions `df47a910c6b2`, `ea91bc340d72`, `a6e0b4c92f31` | PARTIAL | PG integration/CI evidence; real adapters, backup/restore, observability and approvals |
| Phase 11 final audit, UAT, deployment and handover | This document set and updated repository guides | IMPLEMENTED as documentation templates | UAT execution, target deployment configuration and stakeholder sign-off remain outstanding |

## Acceptance evidence rules

Phase reports contain the detailed AC identifiers where available. Preserve their per-criterion limitations; a phase heading or screen does not make every AC complete. For Phase 6/7, the checked-in report is the available scope source. For Phase 9, the supplied prompt record ends mid-sentence. For missing original specifications, request an approved copy and reconcile it before contractual acceptance.
