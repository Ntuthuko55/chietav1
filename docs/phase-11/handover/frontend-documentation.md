# Frontend documentation

The frontend is a Vite React/TypeScript application. Start with `frontend/src/app/routes.tsx` for route-to-page mapping, `frontend/src/app/layouts/` for the authenticated shell, `frontend/src/modules/` for feature screens, `frontend/src/components/` for shared presentation and `frontend/src/design/` for semantic theme tokens.

API calls use the shared client and generated OpenAPI types. Do not hand-edit generated API types; update the backend contract and follow `docs/api/README.md`. Component stories and test commands are documented in `docs/design-system/README.md` and `docs/testing/README.md`. Use synthetic fixtures in tests/stories. Some navigation items remain planned; route/screens do not establish end-to-end acceptance.
