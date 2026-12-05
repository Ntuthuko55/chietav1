# Working on CHIETA Data Lab

- Read [Phase 1 requirements](docs/requirements/phase-1.md) and the [architecture guide](docs/architecture/README.md) before extending the project.
- For APP performance work, also read [Phase 4 status](docs/requirements/phase-4.md) and the relevant performance architecture notes before changing the validation contract.
- Keep shared presentation in `frontend/src/components` and theme values in `frontend/src/design`. Use semantic tokens and keep reusable controls usable by keyboard and screen readers.
- Put feature-specific code in the corresponding module. Keep FastAPI endpoint handlers, services and data access separate.
- Update the relevant Storybook stories and tests when a component changes. Regenerate TypeScript types after editing the OpenAPI contract.
- Use synthetic examples in stories and tests. Keep CHIETA source data, credentials and local environment files out of the repository.
- Keep generated synthetic source files under `data/synthetic`; distinguish them from authorised operational records in API results and reports.
- Run the relevant lint, type, test and licence checks before review. See the [development guide](docs/development/README.md) for commands.
