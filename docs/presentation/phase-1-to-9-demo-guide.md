# CHIETA Data Lab — Phases 1–9 presentation guide

## Suggested presentation length

Plan for about 8 minutes of slides and a 5-minute walkthrough. Keep the story simple:

> The Data Lab takes governed APP data, validates and analyses performance, identifies emerging risks, and gives management a traceable way to respond.

## Slide outline

### 1. Purpose and scope

CHIETA Data Lab is a role-aware performance data and decision-support platform. The phases build one path from data governance to management action, instead of nine unrelated screens.

### 2. Foundations and trusted data — Phases 1–4

- **Phase 1:** React/TypeScript and FastAPI foundations, design system, accessible components and API conventions.
- **Phase 2:** sign-in, MFA, onboarding, role permissions, workspace, navigation and user preferences.
- **Phase 3:** data catalogue, controlled uploads, profiling, mapping, ownership and quarantine/scanning controls.
- **Phase 4:** APP calculations, source-cell evidence, validation findings, exceptions, reconciliation and report exports.

### 3. Performance visibility — Phases 5–7

- **Phase 5:** organisational performance overview, APP scorecard, indicator details and versioned performance classification.
- **Phase 6:** dashboards across the four strategic programmes.
- **Phase 7:** indicator drill-down, comparisons, variance, progress and readiness views.

### 4. Looking ahead — Phase 8

Forecasts, annual achievement estimates, risk alerts, hypothetical scenarios, traceable deterministic insights and PDF/Excel reports. Explain that these are estimates and remain separate from approved targets and actuals.

### 5. Management response — Phase 9

Interventions, corrective actions, improvement plans and milestones, responsibility assignments, decisions, escalations and effectiveness assessments. Phase 8 risks can lead to an intervention only after an authorised user chooses to create one.

### 6. Governance and current boundaries

- The Phase 9 database migration is applied and verified at revision `c91de24b7a60`; all 11 Phase 9 tables were confirmed.
- Automated checks most recently passed: 57 backend tests and 46 frontend tests, plus typecheck, lint, Ruff and production build.
- Synthetic examples are for demonstrations and testing; do not present them as CHIETA operational results.
- Phase 5 classification thresholds are provisional development rules, not approved CHIETA policy.
- Phase 8 forecasts are deterministic estimates without confidence intervals; they do not prove future performance or causation.
- Phase 9 evidence fields hold references/descriptions, not uploaded files. Official escalation thresholds and policies still require approval.
- Phase 4 still has pending scope and acceptance items. Do not describe the whole platform as formally production-approved.

## Five-minute live walkthrough

Use a prepared demo/test environment with clearly labelled synthetic records. The management tables may be empty until records have been created. Do not seed or create demonstration records in a shared operational database during the presentation.

1. **Start and check services.** If the app is not already running, open two PowerShell terminals:

   ```powershell
   cd C:\Users\student\Desktop\CHIETA\backend
   .\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

   ```powershell
   cd C:\Users\student\Desktop\CHIETA\frontend
   npm.cmd run dev
   ```

   Open `http://localhost:5173` and confirm API health at `http://localhost:8000/api/v1/health`.

2. **Sign in before sharing your screen.** Use the designated demo account, complete any required onboarding/MFA, and verify its role permissions. Do not show passwords, MFA setup keys, recovery codes or private environment settings.

3. **Show the performance story.** Open `/performance/scorecard` or `/performance/overview`, then a programme dashboard such as `/performance/programmes/1`. Point out that values come from authorised persisted APP records. If the demo database has no prepared records, use a clearly labelled synthetic example or screenshots rather than trying an unprepared upload live.

4. **Show the prediction-to-action link.** Open `/predictive-analytics/risks`. If a prepared risk is available, follow its intervention link. Explain that creating the intervention is a human-approved action and does not change APP targets or actuals.

5. **Show management oversight.** Open `/management/performance`, then an intervention detail. Point out its status history, milestones and progress updates. Briefly show corrective actions, an improvement plan, or the effectiveness charts at `/management/intervention-effectiveness`.

6. **Close with controls and next steps.** Mention the limits above and that operational use needs approved business rules, authorised data and full role/browser acceptance.

## Rehearsal checklist

- Confirm the demo account can sign in and has the intended role before the meeting.
- Confirm which database the running backend uses; use a demo/test database for demonstration writes.
- Check that the prepared records appear in the scorecard, predictive risk view and Phase 9 dashboards.
- Check upload scanning before the meeting; if the scanner is unavailable, skip the live upload and use prepared records.
- Open each route once, test the projector/screen share, and keep the API health page available in another tab.
- Have screenshots ready for any screen that depends on data not prepared in the demo environment.
