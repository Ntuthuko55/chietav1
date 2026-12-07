# Known limitations

- Original business requirements/UI specification is not included in this checkout; some phase prompts are incomplete or truncated.
- Phase 10 database migrations and PostgreSQL integration test have not been run in the current local environment; shared Supabase remains at the reported Phase 9 revision.
- Full authenticated browser E2E and role matrix are not evidenced.
- Malware scanning must be configured; unavailable scanner leaves uploads quarantined.
- External connector test/sync currently records unavailable; no connector specification or credentials are approved.
- Quality rule execution uses stored profiles and supports a limited set of rule types; raw-value, reference and period-aware checks are incomplete.
- No configured database backup/verification/restore provider, production worker supervisor, infrastructure metrics or centralized log provider.
- Some analytics lack source fields or approved business definitions; missing values are surfaced as unavailable.
- Forecasts do not include statistical confidence intervals; forecasts are not targets or actuals.
- Phase 9 evidence is reference-based; it is not a document upload workflow.
- No legal, security, operational or production approval is recorded here.
