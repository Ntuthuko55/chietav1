# API documentation

The FastAPI contract snapshot is `docs/api/openapi.json`; interactive local documentation is available at `/docs` when the development server is running. Endpoint conventions and generated frontend types are described in `docs/api/README.md`. The recorded snapshot contains 215 paths and 239 operations across 15 tags.

Authentication and authorization are enforced server-side. Use generated client types, do not infer access from frontend visibility, and do not expose credentials or sensitive payloads in logs. API presence does not imply that external adapters are available or that all endpoints have been verified against live PostgreSQL. Regenerate the snapshot/types after contract changes using the API guide.
