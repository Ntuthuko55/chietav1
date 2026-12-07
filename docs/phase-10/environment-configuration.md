# Environment configuration

Phase 10 introduces no new secret environment variables. It uses existing backend identity, database, storage and scanner configuration. External data-source credentials must remain in an approved backend secret manager and may be referenced by identifier only; no frontend credential field exists.

Do not copy real values into documentation, tests, source control or browser responses. Set up scheduler, metrics and backup providers separately before changing their status from unavailable.
