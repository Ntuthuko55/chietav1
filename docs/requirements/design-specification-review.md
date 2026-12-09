# UI/UX specification review

## Source and scope

This review covers two confidential client documents supplied from the user Downloads folder: `CHIETA_Data_Lab_UI-UX_Design_Specification_v1.0.pdf` (298 pages, SHA-256 `bda9699387084c2d4257499d7e0f91b7fd499ec40740b94cfb88d9c823af3004`) and `CHIETA_Data_Lab_Client_BRD_Final (1) (1).docx` (dated 5 November 2026). Both remain outside the repository; only source-grounded reviews and traceability are checked in.

The UI/UX PDF says it is submitted for CHIETA review. Appendix B contains open product decisions and some dashboards are marked proposed. The client BRD says it is submitted for provider review and leaves delivery dependencies, measurable acceptance thresholds and prototype selection to agreement. Neither document is treated as final signed acceptance. The source BRD has now been located and is included in traceability; its absence must not be listed as a gap. Confirm document status and agreed requirements with the client.

## Current repository coverage

The inventory compares the specification routes with the explicit React router and the corresponding shared shell/feature routes. A route match does not prove the screen meets its visual, accessibility, data, permission, export, responsive or user-acceptance criteria. A component-level conformance review and approved-data UAT remain outstanding.

| Router inventory | Screen count |
|---|---:|
| Corresponding feature route found | 36 |
| Shared shell/overlay interaction | 3 |
| No dedicated route found | 39 |
| Total in PDF | 78 |

The implemented routes cover identity, the catalogue/upload flow, a subset of preparation and data-quality views, APP performance workflows, and some settings. The specification also asks for broader workbench, narrative and Board report, dashboard authoring and viewing (40 dashboards), experiment/model review, and administration journeys. Those screens are not individually routed in the current application. Unknown destinations currently show the planned-module placeholder.

## Screen-by-screen route inventory

| ID | Screen | PDF route | Router finding | Scope evidence |
|---|---|---|---|---|
| S-01 | Application shell & mega-navigation | / (authenticated layout wrapper: `<AppShell/>`) | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| S-02 | Global search & command palette | Overlay on every route (shortcut Ctrl/Cmd K, or ‘/’) | Shared shell/overlay | The corresponding shared interaction is present; this inventory does not verify every behavior or acceptance criterion. |
| S-03 | Home workspace (role-based) | /home | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| S-04 | User menu, period selector & notifications | Top bar components: <NotificationPanel/>, <PeriodSelector/>, <UserMenu/> | Shared shell/overlay | The corresponding shared interaction is present; this inventory does not verify every behavior or acceptance criterion. |
| A-01 | Sign-in | /login | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| A-02 | Multi-factor verification | /login/mfa · /settings/security/mfa-setup | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| A-03 | First sign-in: password, confidentiality & POPIA | /onboarding | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| A-04 | Session timeout & account lock | Global modal; /signed-out; /account-disabled | Timeout warning deferred by user | The shell no longer shows the T-2 minute countdown warning. Login, server-side session expiry and account lock enforcement remain active; dedicated signed-out/account-disabled routes are not verified. |
| A-05 | Profile, preferences & accessibility | /settings/{profile\|preferences\|accessibility\|security\|purposes\|notifications} | Feature route found | Profile and security settings routes exist, but the specification also calls for preferences, accessibility, purposes and other settings coverage. |
| A-06 | Notification settings | /settings/notifications | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| B-01 | Dataset catalogue | /catalogue?category=&owner=&sensitivity=&q= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-02 | Dataset detail — overview & versions | /catalogue/{datasetId}?tab=overview | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-03 | Dataset detail — schema & profile | /catalogue/{id}?tab=schema&sheet= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-04 | Upload wizard 1 — select file & sheets | /catalogue/upload?step=1 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-05 | Upload wizard 2 — owner authorisation & purpose | /catalogue/upload?step=2 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-06 | Upload wizard 3 — mapping & structure | /catalogue/upload?step=3 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-07 | Upload wizard 4 — sensitivity & masking | /catalogue/upload?step=4 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-08 | Upload wizard 5 — review & submit | /catalogue/upload?step=5 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| B-09 | Authorisation request queue (Data Owner) | /catalogue/authorisations?status=pending | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| C-01 | Preparation recipe builder | /prep/recipes/{recipeId} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| C-02 | Validation rules editor | /prep/rules/{ruleSetId} | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| C-03 | Masking & privacy policies | /prep/privacy | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| C-04 | Data quality scorecard (DB-30) | /prep/quality (also Dashboard DB-30) | Feature route found | The governance data-quality route and persisted monitoring/issues views exist; this does not establish every preparation-dashboard criterion. |
| C-05 | Quality issue detail & resolution | /prep/quality/issues/{issueId} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| C-06 | Reconciliation workspace (DB-31) | /prep/reconciliation?period= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| C-07 | Lineage explorer (DB-32) | /prep/lineage?entity=fact&id= | Feature route found | A governance data-lineage route exists; screen-level preparation-workflow criteria remain unverified. |
| C-08 | Versions & publishing | /prep/datasets/{id}/publish | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-01 | Data explorer (no-code) | /workbench/explore?dataset=&filters= | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-02 | Chart builder | /workbench/charts/{chartId} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-03 | SQL editor | /workbench/sql/{queryId} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-04 | Notebooks | /workbench/notebooks/{id} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-05 | Saved analyses library | /workbench/analyses | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-06 | Share & reproducibility | Modal on any analysis/dashboard | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| D-07 | Business glossary | /workbench/glossary/{termId} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| E-01 | DB-25A Organisational performance overview | /performance/overview?fy=2026-27&period=H1&v=3 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-02 | DB-25B Programme 1 – Administration | /performance/programmes/P1 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-03 | DB-25C Programme 2 – Research & Skills Planning | /performance/programmes/P2 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-04 | DB-25D Programme 3 – overview | /performance/programmes/P3?tab=overview | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-05 | DB-25D Programme 3 – category tab | /performance/programmes/P3?tab=artisan&cats= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-06 | DB-25E Programme 4 – ETQA | /performance/programmes/P4 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-07 | DB-25F Master APP indicator scorecard | /performance/scorecard?programme=&status=&q=&page= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-08 | Indicator drill-down & narrative panel | /performance/indicators/3.40?fy=&period= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-09 | DB-26A Quarterly performance comparison | /performance/quarterly?indicator= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-10 | DB-26B Six-monthly performance report | /performance/reports/period?type=H1 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-11 | DB-26C Annual target progress | /performance/annual-progress?filter= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-12 | DB-26D Ahead-of-schedule performance | /performance/ahead | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-13 | DB-26E Upcoming target readiness | /performance/upcoming?due=Q3 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-14 | DB-27A Variance & explanations | /performance/variance | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-15 | DB-27B High achievement analysis | /performance/high-achievement?threshold=175 | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-16 | DB-31A APP data validation & reconciliation | /performance/validation?version= | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| E-17 | DB-27C Narrative report builder | /performance/narratives/{reportId}/edit | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| E-18 | Generated report preview & export | /performance/narratives/{id}/preview | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| E-19 | DB-27D Governing Board report centre | /performance/board-reports/{id} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| E-20 | Status rules & four-robot configuration | /performance/settings/status-rules | Feature route found | A corresponding feature route is present. This proves navigation/feature presence only; screen-specific behavior and acceptance criteria remain unverified. |
| F-01 | Dashboard library (DB-01…DB-40) | /dashboards?group=&filter= | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-02 | DB-01 Executive Management | /dashboards/DB-01 | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-03 | DB-03 Early Warning & Management Risk | /dashboards/DB-03 | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-04 | DB-06 Commitment vs Expenditure | /dashboards/DB-06 | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-05 | DB-12 Funding vs Delivery (cross-source) | /dashboards/DB-12 | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-06 | Dashboard builder | /dashboards/{id}/edit | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-07 | Export & schedule | Modal on any dashboard | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-08 | Data binding & refresh with new extract | /dashboards/{id}/bindings | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| F-09 | Presentation mode (Board) | /dashboards/{id}/present?slide= | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-01 | Experiment registry | /lab/experiments | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-02 | Hypothesis test | /lab/experiments/{id}/test | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-03 | Scenario comparison (what-if) | /lab/experiments/{id}/scenarios | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-04 | Model trial results (DB-35) | /lab/experiments/{id}/model | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-05 | Bias & explainability review | /lab/experiments/{id}/review | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| G-06 | Approval gate | /lab/approvals | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-01 | Users & roles | /admin/users | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-02 | Permission matrix | /admin/permissions | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-03 | Audit log explorer | /admin/audit?from=&to=&user=&action= | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-04 | POPIA processing register | /admin/popia | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-05 | Incident reporting | /incidents/new | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-06 | Student co-development hub | /admin/students | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-07 | Licences & dependencies | /admin/licences | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-08 | System settings & security policy | /admin/settings/{tab} | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |
| H-09 | Help & training centre | /help | No dedicated route found | No dedicated route/component for this screen was found in the current router; unmatched paths fall through to the planned-module placeholder. |

## Verification performed

- Read the supplied PDF, including its screen and dashboard inventory, and extracted the 78 screen titles from their source pages in plain-text mode to avoid the split-word artifacts from layout extraction.
- Compared the screen URLs with `frontend/src/app/routes.tsx` and inspected the shell and feature routes used for equivalent screens.
- Kept the confidential source PDF outside Git. The local extraction files remain in the ignored `.phase1-review` work directory.
- The route inventory is a gap map, not a claim of full UI/UX conformance. Every found route still needs criteria-level review against the specification and role/data states.

## Prioritized next work

1. Confirm the supplied client BRD and resolve the UI/UX PDF open choices and proposed dashboards with CHIETA.
2. Agree a screen-by-screen implementation priority and criteria for the 39 screens without dedicated routes, starting with workbench, dashboards, report narratives and administration.
3. For existing routes, review layout, responsive states, permissions, accessibility, error/loading/empty states, API fields and exports against the relevant PDF page; add focused stories and acceptance tests.
4. Run approved role-based UAT with synthetic fixtures first. Use operational records only after the data owner authorizes them.

## Limits

This pass does not implement the 39 missing screen routes or the 40 dashboard catalogue, and does not constitute sign-off. The attached PDF labels itself for review and contains undecided recommendations. The catalogue profile now charts saved-profile missingness and distinct values; governance quality and audit views chart the permission-filtered findings and events they already receive. The C-04 five-dimension scorecard still lacks its specified scorecard/trend API, so no per-dimension pass scores or heat map are inferred. Operational inputs listed in the PDF require authorized sources; no values, policies or approval decisions were invented. The session-expiry warning is temporarily hidden at the user's request; server-side expiry remains enforced.
