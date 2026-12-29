# Changelog

## v0.1.0 - 2026-12-29

- Shipped the first operator dashboard with explicit API connection setup, in-memory operator authentication, agent lifecycle controls, permission management, and searchable decision history.
- Added a responsive dark layout with clear disconnected, empty, error, and live-data states.
- Added a GitHub Actions workflow to build and publish the dashboard to GitHub Pages at `/trustmesh/`.
- Documented the static-hosting boundary, API CORS setup, and safe runtime operator-token handling.

## Unreleased

- Added the initial TRUSTMESH backend foundation for agent identity, authorization, protected synthetic execution, and decision auditing.
- Added a Python SDK, security regression tests, architecture and threat documentation, repository workflow guidance, and continuity records.
- Documented current limitations, including required secret configuration, public registration, unverified PostgreSQL support, and no durable human approval workflow.
- Token issuance and verification now fail closed unless a signing key of at least 32 bytes is configured; added SQLite temporary-grant coverage.
- Restricted registry, grant, and audit reads to authenticated operators.
- Added a basic dark operator dashboard connected to backend agent, grant, and audit endpoints.
- Lifecycle changes now invalidate prior agent tokens, and revoked identities cannot be reactivated.
- Added independent domain/agent/version-bound authentication challenges with one-use replay protection and per-agent concurrency controls.
- Added operator-controlled public-key rotation, strict minimum secret lengths, unsupported-operation denial, and a database readiness endpoint.
- Fixed SDK audit calls to use operator credentials, added an end-to-end protected-agent example, and expanded security regression tests.
- Added an independent review and selected improvement plan; GPT ADA was unavailable in the runtime and was not claimed as consulted.
- Added Alembic baseline and credential-version revisions, readiness checks against the real schema, and clean/legacy SQLite migration tests.
