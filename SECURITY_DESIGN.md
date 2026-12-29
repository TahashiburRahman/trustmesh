# Security design

## Identity and credentials

Registration stores a validated raw Ed25519 public key and returns a random UUID. It does not prove control of the key at enrollment, and creates a `PENDING` record. An operator must activate the record. Authentication issues independent random 32-byte URL-safe challenges, valid for 60 seconds. The agent signs a domain-separated message containing the agent ID, credential version, and challenge. Invalid proofs do not consume a challenge; valid challenges are consumed once under a per-agent lock. Success yields an HMAC-signed bearer token with a configurable short TTL. Token issuance and verification fail closed unless a signing key of at least 32 bytes is configured. Tokens include an agent credential version. Lifecycle changes and operator key rotation increment the version, invalidating earlier tokens; revoked credentials cannot be reactivated or rotated.

Key rotation is operator-controlled and immediate; proof-of-possession transition, revocation history, and old/new key overlap are not implemented. Agent access tokens remain ordinary bearer tokens and can be replayed if stolen before expiry.

## Authorization

The policy package matches exact agent ID, resource, and action. A grant is inapplicable if revoked or expired. Inactive agent denies before grant matching. Precedence is deterministic: `DENY`, `REQUIRE_APPROVAL`, then `ALLOW`; no match is deny. Only the operator endpoint mutates grants. Agents cannot request or self-assign grants.

## Enforcement and audit

Gateway authenticates, serializes same-agent operations within the process, loads grants, evaluates, and commits an audit event before dispatch. The executor runs only for `ALLOW` and a supported resource/action. The current executor accepts only `demo://welcome.txt` plus `read`, returning constant synthetic text. It performs no filesystem or network access. A database/audit commit failure stops dispatch.

Audit records include event ID, timestamp, agent, action, resource, decision, policy ID, reason, and correlation ID. They omit request bodies, credentials, and tool output. The database owner can still alter records; immutable/tamper-evident retention is not supplied.

## Operational requirements

Set strong unique operator and signing secrets of at least 32 bytes; use TLS; restrict network access; back up and protect the database; and do not treat the sample configuration as production-ready. Per-agent locks and challenge storage are process-local and do not coordinate multiple workers or replicas. See [THREAT_MODEL.md](THREAT_MODEL.md).
