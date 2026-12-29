# Architecture

## Current shape

TRUSTMESH is a modular monolith. `trustmesh.policy` is a pure evaluator with no HTTP or persistence dependency. `trustmesh.api` authenticates requests, loads current state, invokes policy evaluation, commits an audit event, and only then dispatches an allowed action to a fixed tool. `trustmesh.db` owns SQLAlchemy models and session setup. `trustmesh.sdk` is an HTTP client, not an alternate authority.

```text
Agent with Ed25519 key
  -> registration (PENDING)
  -> operator activation and grant management
  -> domain-bound one-use challenge -> short-lived bearer token
  -> gateway -> active identity -> deterministic policy -> audit commit
                                                   -> ALLOW only -> fixed synthetic tool
```

The dashboard is a small React/Vite operator interface backed by the API. MCP/A2A adapters, external tool connectors, distributed deployment, and cryptographic audit integrity are not implemented.

The dashboard is a static client and can be hosted on GitHub Pages. Pages does not run the FastAPI service: operators must supply a separately hosted API URL, and that API must allow the exact Pages origin through its CORS configuration. The operator token is entered at runtime and kept in browser page memory; it must not be embedded in the dashboard build.

## Trust boundaries

- The agent controls its private key and all request fields; neither declared capabilities nor names grant access.
- The operator controls activation, suspension, revocation, and grant mutation through an administrative bearer secret.
- The API process and database are trusted in this iteration. Database administrators can modify audit rows; tamper-evident storage is future work.
- The demo tool returns a constant synthetic value and cannot read host files.
- Agent access tokens are process-signed and checked against live agent status on every gateway call, so suspension/revocation takes effect immediately.
- Operator key rotation and lifecycle changes increment the credential version, invalidating existing tokens.
- Same-agent authentication, status changes, and gateway actions are serialized with in-process locks. This does not provide cross-process coordination.

## Persistence and transactions

SQLAlchemy models support SQLite locally and PostgreSQL via `TRUSTMESH_DATABASE_URL`. Alembic owns schema changes; run `alembic upgrade head` before startup. Revision 0001 creates or adopts the complete legacy `create_all` schema; revision 0002 adds credential version. Partial or unrecognized schemas fail migration instead of being silently overwritten. The API does not create tables implicitly, and readiness fails if required schema is absent. SQLite migrations are tested; PostgreSQL has not yet been exercised. A gateway decision event is committed before tool dispatch. A transaction or audit commit failure therefore blocks dispatch. A tool failure can still follow an `ALLOW` decision because execution outcomes are not separately persisted.

## Extension rules

Keep policy semantics in the pure evaluator. Put production tool adapters behind an explicit registry with bounded arguments and resource identifiers. Add schema migrations before changing deployed data. Add MCP/A2A integration only at protocol boundaries and follow their current specifications rather than redefining transport authentication.
