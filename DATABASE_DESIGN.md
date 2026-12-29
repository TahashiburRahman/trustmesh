# Database design

Current SQLAlchemy tables:

| Table | Purpose | Important fields |
|---|---|---|
| `agents` | Identity registry and lifecycle | UUID, name, owner, public key, status, credential version, creation and revocation timestamps |
| `grants` | Operator-managed authorization rules | Agent FK, exact resource/action, effect, expiration, revoked flag |
| `audit_events` | Gateway decision metadata | Event UUID, agent, timestamp, resource/action, decision, policy, reason, correlation UUID |

Alembic revision `0001_initial` creates or adopts the known pre-version schema; revision `0002_credential_version` adds the token-generation field. SQLite clean upgrade/downgrade and adoption of a complete legacy `create_all` schema are tested. Partial/unrecognized schemas fail closed. PostgreSQL is configurable but not verified. JSON capabilities are stored as serialized text because they are descriptive metadata only and do not affect access decisions. Audit events intentionally have no payload or credential column.

Public-key rotation replaces the registered Ed25519 key and increments `credential_version`, invalidating older tokens/challenges. Lifecycle changes also increment the version. Before deployment, verify migrations on PostgreSQL and add database-level append-only controls or an external immutable sink, explicit indexes/retention, tenant scoping, and cross-process concurrency semantics. Grant IDs identify individual rules; revocation is a soft update so the decision history can retain the policy identifier.
