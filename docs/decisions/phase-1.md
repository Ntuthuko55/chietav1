# Phase 1 decisions

## Phase 2 identity boundaries

The identity model uses PostgreSQL, HTTP-only opaque session cookies, a separate CSRF cookie/header, server-checked permissions and a local synthetic-account sign-in path for development only. Production cannot start with local sign-in enabled or without OIDC, stable session/MFA secrets and disabled API docs. The OIDC provider, exact MFA claims, legal text, role matrix and account provisioning process require CHIETA approval. Seeded policies are drafts and do not imply legal or POPIA approval. See the [Phase 2 requirements](../requirements/phase-2.md).

## Brand assets

The design reference uses a simple gold CH mark in the shell examples. The development home uses a text-based CHIETA wordmark treatment pending a supplied official brand asset.

## Component and API boundaries

Phase 1 separates presentation status, analytical flags and data classification from future rules that calculate those values. FastAPI is the OpenAPI source of truth. The React client consumes the generated TypeScript contract and uses one transport for API requests.

## Open product decisions

The specification’s Appendix B records CHIETA decisions on the identity provider, narrative export and approval, early-achievement presentation, headline Board metric, mobile scope, storage licensing, accessibility standard, prototype topic and proposed dashboard names. Phase 1 uses the established WCAG 2.1 AA baseline and leaves those product choices for the applicable design reviews.
