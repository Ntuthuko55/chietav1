# Known limitations

- The supplied client BRD and UI/UX PDF are submitted for review, with open decisions and acceptance thresholds still needing confirmation. Phase 9 source prompt is incomplete. The route inventory and uncovered screens are recorded in `../requirements/design-specification-review.md`.
- The configured database responded to a read-only connectivity check at migration head `a6e0b4c92f31`. The complete migration chain and both PostgreSQL integration tests passed on isolated temporary databases. No shared/production migration or recovery drill was run.
- Full authenticated browser E2E and role matrix are not evidenced.
- The configured local ClamAV service responded PONG. The integration test uses a scanner stub; production scanner approval and clean/infected UAT evidence remain outstanding.
- External connector test/sync currently records unavailable; no connector specification or credentials are approved.
- Quality rule execution uses stored profiles and supports a limited set of rule types; raw-value, reference and period-aware checks are incomplete.
- No configured database backup/verification/restore provider, production worker supervisor, infrastructure metrics or centralized log provider.
- Some analytics lack source fields or approved business definitions; missing values are surfaced as unavailable.
- Forecasts do not include statistical confidence intervals; forecasts are not targets or actuals.
- Phase 9 evidence is reference-based; it is not a document upload workflow.
- No legal, security, operational or production approval is recorded here.
