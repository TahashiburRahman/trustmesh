# Independent security and engineering review

**GPT ADA consultation status:** unavailable in this environment. The model list exposed only GPT-6 Luna and GPT-5.6 Luna, so no GPT ADA review was performed or implied. This document records an independent code review of the actual local workspace and relevant standards.

**Review date:** 2026-12-29
**Repository state:** the workspace had no `.git` directory and no configured Git remote. The current GitHub repository structure therefore could not be inspected.

This review describes the code at the start of the second iteration. Selected fixes, including Alembic migrations, were implemented after the review; the disposition is recorded below and in `IMPROVEMENT_PLAN.md`.

## Executive assessment

TRUSTMESH addresses a real integration problem: agent tool calls need an enforcement point outside the model that binds caller identity, resource/action policy, and audit evidence. Current code demonstrates that narrow path for one synthetic tool. It is not yet a security gateway for arbitrary agents or tools. OWASP recommends authorization checks outside the agent at pre-execution boundaries and structured decision metadata; TRUSTMESH follows that direction for this demo path, while lacking real framework hooks and external tool adapters. [OWASP AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)

## Findings by requested question

### 1. Meaningful problem and existing work

Yes, the problem is meaningful as an enforcement and observability integration layer. It overlaps with OAuth authorization, MCP transport authorization, workload identity systems such as SPIFFE/SPIRE, policy engines, and agent framework pre-tool hooks. TRUSTMESH should compose with those standards and make per-action policy decisions/audit interoperable. Its current custom operator token is not an OAuth authorization server; Ed25519 enrollment is not workload attestation.

### 2. Architecture gaps

- No external tool adapter or framework hook proves that every real action passes through TRUSTMESH.
- One shared operator bearer token grants all admin powers. There are no operator principals, scopes, MFA, or attribution.
- SQLite is the only exercised database. `create_all` has no migration/upgrade path.
- In-process challenge storage and per-agent locks do not coordinate across workers or replicas.
- Audit storage is a mutable table owned by the same database administrator.
- No approval workflow exists. `REQUIRE_APPROVAL` is safely non-executing, but there is no request ID, reviewer identity, expiry, or one-use approval decision.

### 3. Bypass and permission escalation

The HTTP gateway denies by default, checks the active agent from persisted state, and allows grant mutation only through operator auth. The synthetic tool cannot reach host files. Tests prove deny/approval do not call it. An agent cannot self-create a grant through the public API.

The broader bypass claim is unproven: application code can call internal functions directly, and external tools are not integrated. The enforcement guarantee applies only to calls made through this API endpoint. Invalid resource/action combinations are now denied before dispatch, even if a matching grant exists.

### 4. Cryptographic identity, authentication, and rotation

Identity proves possession of the public key registered by an operator. Name, owner, and capabilities are metadata claims; there is no runtime workload attestation or binding to SPIFFE/A2A identity. Registration is public and pending until operator activation.

The first iteration had one challenge slot per agent, allowed a failed signature to consume that challenge, and signed only a random nonce. This iteration allows independent outstanding challenges, signs a domain/agent/version-bound message, retains challenges after invalid proofs, and atomically consumes valid proofs. It adds operator-controlled public-key rotation and credential-version invalidation. Agent access tokens remain bearer tokens and can be replayed if stolen until expiry or credential rotation. OAuth 2.0 Security BCP recommends sender-constraining access tokens where feasible; a standard DPoP or mTLS integration is a future design task rather than a new proprietary request-signature scheme. [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)

### 5. Policy and approval

Policy matching is exact on agent/resource/action, filters expired/revoked rules, and deterministically applies deny > approval > allow > default deny. Only operator-authenticated APIs create or revoke grants. The principal risks are shared operator secret compromise and eventual policy growth: no tenant boundaries, policy versioning, conditions, or scoped administrative roles exist.

Approval cannot currently be forged or replayed because there is no approval completion endpoint; `REQUIRE_APPROVAL` records a decision and does not invoke the tool. Keep it that way until approval is modeled as a durable, actor-bound, expiring, one-use server-side authorization.

### 6. Gateway, failure handling, and audit

The gateway commits a decision event before execution, so a DB/audit commit failure blocks dispatch. Same-agent gateway calls and lifecycle/credential changes are serialized in one process, preventing a local status-change TOCTOU around the synthetic dispatch. The guarantee does not hold across multiple worker processes. A real remote tool would need a defined timeout, idempotency, execution result event, and reconciliation behavior.

Audit rows omit credential and payload fields, but the DB owner can update/delete them. An `ALLOW` event means the policy decision was allow, not that the tool succeeded. There is no external append-only sink, hash chain, retention policy, or audit for operator policy mutations.

### 7. Availability, concurrency, and scalability

The service fails closed if identity/policy/database checks or audit commit fail. Liveness and DB readiness endpoints now differ. Public registration and challenge issuance still lack rate limits. In-memory locks serialize only within a process and scale poorly with multi-process deployment; PostgreSQL row locks/transaction design or another shared coordination mechanism must replace them before horizontal scaling. The current monolith and exact-match policy are appropriate for the demonstrated scope; microservices would add risk without a need.

### 8. Developer usefulness

The SDK’s initial `audit_events` implementation used an agent bearer token against an operator-only endpoint and always failed. It now accepts a separate optional operator token for operator methods. An end-to-end synthetic protected-agent example is included. The next useful step is an adapter contract for one agent runtime/tool system, with fail-closed tests at its actual pre-execution hook.

## Verified defects and dispositions

| Finding | Severity | Disposition |
|---|---:|---|
| SDK audit request used agent auth for an operator endpoint | High for SDK correctness | Fixed; SDK now uses a separate operator token and has a transport-level test |
| One outstanding challenge per agent; invalid signature consumed it | Medium (DoS/reliability) | Fixed with independent, bounded, expiring challenges and consume-on-valid behavior |
| Challenge signature lacked agent/version domain binding | Medium (protocol hygiene) | Fixed with a canonical domain-separated message |
| Status and gateway could race inside one process | High for revoke/suspend semantics | Fixed for a single process with per-agent locks; cross-process limitation remains |
| Public-key rotation endpoint absent | High lifecycle gap | Added operator rotation; increments credential version and invalidates old credentials |
| Short operator secrets accepted | High configuration weakness | Admin endpoints now fail closed for secrets shorter than 32 bytes |
| Arbitrary resource/action could receive ALLOW then fail in tool dispatch | Medium observability/control gap | Unsupported operation now receives an audited DENY before dispatch |
| No database readiness endpoint | Reliability gap | Added `/health/ready` |
| No migration history; existing `create_all` databases had no credential-version upgrade path | Reliability/data-preservation gap | Added Alembic revisions; clean upgrade/downgrade and legacy schema adoption with row preservation are tested on SQLite |

## Recommendations not selected now

- **DPoP/mTLS sender-constrained access tokens:** important before exposed or high-risk deployments, but should use the standard protocol and have a clear identity-provider/transport integration. Custom per-request signatures would create a second proprietary auth protocol.
- **Hash-chained audit records:** rejected as a local-only quick fix because concurrent writers, key custody, export/retention, and verification would remain unresolved. Plan an external append-only sink with defined operator separation.
- **In-memory rate limiting:** rejected as misleading across workers and behind proxies. Add a trusted ingress limiter with explicit proxy/IP semantics or a shared limiter once deployment topology is known.
- **Microservices, Kubernetes, broad policy language:** rejected for this iteration; current scope does not justify their added operational surface.

## Independent references

- [OWASP AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)
- [MCP Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- [SPIFFE Workload API](https://spiffe.io/docs/latest/spiffe-specs/spiffe_workload_api/)
- [OAuth 2.0 Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)
