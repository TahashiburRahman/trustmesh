# Threat model

## Scope

The current milestone protects one fixed synthetic resource behind a single-process FastAPI service. It covers agent authentication, operator-controlled authorization, and decision audit events. It does not claim to secure arbitrary agent runtimes or third-party tools.

## Assets

- Agent private keys and bearer tokens.
- Operator administration token and signing key.
- Agent lifecycle state and permission grants.
- Protected tool inputs and outputs.
- Audit event integrity and availability.

## Adversaries and threats

- An unregistered or suspended agent attempts to call the gateway.
- A registered agent forges identity, replays a challenge, or invents capabilities.
- An agent requests an ungranted action or exploits conflicting/expired policy.
- A caller attempts to use admin routes without operator credentials.
- A malformed resource string attempts filesystem traversal or arbitrary command execution.
- A compromised application/database operator tampers with records.
- Logs or errors disclose credentials, private keys, or sensitive payloads.

## Controls implemented

- Ed25519 proof of possession over a short-lived, domain/agent/version-bound one-use challenge. Invalid signatures do not consume it, and concurrent replays allow at most one successful exchange.
- New identities start pending; only the separately configured operator token can activate or suspend them.
- Short-lived HMAC-signed tokens, plus a live status lookup on each protected request.
- Lifecycle changes increment the token credential version; revoked agents cannot be reactivated.
- Operator public-key rotation increments the version and invalidates earlier bearer tokens.
- Same-agent status changes, authentication exchanges, and gateway actions are serialized within one process.
- Default deny; explicit deny > approval > allow; expired and revoked grants are ignored.
- Policy check occurs before the executor call. Approval and deny paths return without invoking it.
- A database/audit commit failure blocks execution; unsupported resource/action pairs are audited as denied before dispatch.
- The only tool uses a fixed in-memory map; request values cannot select a host path.
- Audit records contain decision metadata and correlation ID, not credentials or payload.

## Residual risks and limitations

- A unique high-entropy signing key and operator token of at least 32 bytes must be configured. The operator token is a shared static bearer value with no scoped identities or MFA.
- Challenge state and locks are process-local; restart clears outstanding challenges, and multiple workers/replicas do not coordinate locks or replay state. Challenge memory is capped and expired entries are cleaned on challenge issuance. Rate limiting remains absent.
- Agent access tokens are bearer credentials. A stolen token can be replayed until expiry or lifecycle/key rotation; sender-constrained DPoP/mTLS is not implemented.
- There is no TLS configuration in the app. Deploy only behind a correctly configured TLS boundary; bearer credentials over plain HTTP are unsafe outside loopback development.
- Alembic migrations are in place and SQLite upgrade/downgrade is tested. PostgreSQL behavior and multi-process administration have not been verified or production hardened.
- Audit rows are mutable by the database owner and not cryptographically chained or externally shipped.
- Registration is open and can be abused for resource exhaustion; there is no tenant model or registration policy.
- The signing key and operator token are environment variables and no secret-manager integration exists.
- Registration and health are public. Registry, grant, and audit listing endpoints require the operator bearer token.
- `REQUIRE_APPROVAL` is a non-executing decision only; there is no approval record or approval completion API.
- No MCP/A2A integration, SDK packaging, rate limits, or external monitoring exists.

## Security validation

Tests cover signature proof, pending activation, policy conflicts/expiry/revocation, suspension, audit omission of payload, and the denial/approval executor non-invocation invariant. See `PROJECT_STATE.md` for observed test status. This is not an independent security review.
