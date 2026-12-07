# Deployment guide

Deploy the backend and frontend using the existing Phase 1–9 procedures. Review all three Phase 10 revisions, apply them to a disposable development PostgreSQL database, deploy the API, and run the governance worker as a separately supervised process. Verify the current Alembic revision and exercise governance routes with permitted synthetic accounts. The GitHub Actions workflow now includes an ephemeral PostgreSQL migration/worker/access-control integration test; it must pass before deployment review.

No production process supervisor, metrics/log provider or database backup provider is configured in this repository. Do not run the Phase 10 migration against production as part of this code change. Follow the organisation's approved change window, tested backup and rollback plan. A rollback drops the new governance tables, finding workflow columns and permission grants and therefore removes Phase 10 metadata.
