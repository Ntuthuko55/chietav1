# Phase 9 overview

Phase 9 adds management workflows for turning an identified performance issue into a tracked management response. It extends the existing FastAPI modular monolith, React application, SQLAlchemy model registry, role permissions, navigation and API schema.

## Screens

| Screen | Route | Purpose |
|---|---|---|
| E-24 | `/management/performance` | Management KPIs, programme overview, attention queue and visible Phase 8 risks |
| E-25 | `/management/interventions` | Intervention register, creation and detail lifecycle |
| E-26 | `/management/corrective-actions` | Action assignment, due dates, review and verification |
| E-27 | `/management/improvement-plans` | Improvement plan preparation, review lifecycle and milestone tracking |
| E-28 | `/management/accountability` | Operational responsibility assignments |
| E-29 | `/management/decisions` | Decision creation, submission, approval and implementation tracking |
| E-30 | `/management/escalations` | Escalation status and history |
| E-31 | `/management/intervention-effectiveness` | Intervention assessments and effectiveness summary |

Management records are kept separate from official APP indicator targets and actuals. Phase 8 risk records can be linked to an intervention after an authorised user chooses to create one. Risk visibility is checked against the user's permitted performance rows before showing or linking the forecast.

## Configuration

The Phase 9 migration seeds proposed intervention types, decision categories and effectiveness outcomes in `strategic_management_options`. An administrator with `settings:manage` can replace a category's active choices through `PUT /api/v1/strategic-management/options/{category}`. Supported category names are `intervention-types`, `decision-categories` and `effectiveness-outcomes`. Existing records retain their stored code after an option is disabled.

Overdue actions are calculated from the due date in the current application date context. No organisation-specific escalation thresholds, management levels or automatic escalation policies are introduced. Configure and approve those rules with the organisation before automating them.

## Evidence and causal claims

The current forms capture evidence references and reviewer notes. They do not upload or store files. Use the governed catalogue/document service for files; Phase 9 does not bypass its scan and authorization checks. Effectiveness assessments record observed values and user-entered findings. An increase after an intervention is not presented as proof that the intervention caused the increase.

Root-cause assessments are labelled user-provided or reviewed. The application does not generate root causes from correlations or forecasts.
