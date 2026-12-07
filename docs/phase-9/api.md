# Phase 9 API

All routes are under `/api/v1/strategic-management` and use the application's authenticated session, onboarding, CSRF and permission dependencies.

| Endpoint group | Routes |
|---|---|
| Options | `GET /options`, administrator `PUT /options/{category}` |
| Management oversight | `GET /dashboard` |
| Interventions | `GET/POST /interventions`, `GET/PATCH /interventions/{id}`, `POST /interventions/{id}/submit`, `/approve`, `/transition`, `/update-progress`, `/milestones`; `PATCH /milestones/{id}` |
| Corrective actions | `GET/POST /actions`, `GET/PATCH /actions/{id}`, `POST /actions/{id}/submit-for-review`, `/verify` |
| Improvement plans | `GET/POST /improvement-plans`, `GET/PATCH /improvement-plans/{id}`, `POST /improvement-plans/{id}/milestones`, `PATCH /improvement-plan-milestones/{id}` |
| Accountability | `GET /accountability`, `POST /assignments`, `PATCH /assignments/{id}` |
| Decisions | `GET/POST /decisions`, `GET /decisions/{id}`, `POST /decisions/{id}/submit`, `/approve`, `/transition` |
| Escalations | `GET/POST /escalations`, `GET /escalations/{id}`, `POST /escalations/{id}/resolve` |
| Effectiveness | `GET /effectiveness/overview`, `GET /effectiveness/interventions`, `POST /effectiveness/assessments` |
| Export | `GET /exports/actions.csv` |

Lists support bounded server-side pagination and relevant filters. State changes validate lifecycle transitions, append actor/time/reason history and write audit events. Completion verification is permission-gated. Export is permission-gated and contains operational assignment fields; treat the downloaded file as restricted management information.
