# Iteration 2 improvement plan

Priorities reflect verified code findings and this repository's current single-process synthetic-tool scope.

| Priority | Selected work | Acceptance criteria | Status |
|---|---|---|---|
| P1 | Make authentication challenge-bound, agent-bound, version-bound, expiring, one-use, and concurrency-safe | Bad proof does not consume; replay yields one success; cross-agent signature fails; challenge set is bounded | Implemented; tests added |
| P1 | Close status-change/gateway race for the supported single-process deployment | Same-agent suspend/revoke/rotate and gateway dispatch serialize; old token fails after lifecycle/key change | Implemented; tests added; multi-process coordination remains explicitly unsupported |
| P1 | Add operator-controlled public-key rotation | Rotation requires operator token, rejects revoked identities, increments credential version, invalidates old token/key | Implemented; tests added |
| P1 | Enforce configuration/request bounds and deny unsupported tool operations | Weak operator/signing secrets fail closed; oversized fields and timezone-less expirations are rejected; invalid tool/action is audited DENY with no executor call | Implemented; tests added |
| P2 | Fix SDK credential separation and provide a real protected-agent example | Agent operations use agent token; operator actions/audit use separate operator token; example runs through API | Implemented and exercised against live local API |
| P3 | Improve health and concurrent single-process behavior | DB readiness endpoint works; concurrent same-agent replay has at most one success; concurrent allowed requests are all audited | Implemented and tested |
| P4 | Document external standard and remaining boundaries | Review/plan, threat model, architecture, API and state describe actual behavior and limits | Implemented |
| P5 | Production reliability and interoperability | PostgreSQL integration, shared replay/locking, ingress rate limits, external audit, admin identities, DPoP/mTLS, and one real adapter | Deferred; deployment topology and interoperability target need to be selected. SQLite migrations are implemented and tested. |

## Verification

Run `python -m pytest -q`, `python -m compileall -q trustmesh tests examples`, and `npm --prefix apps/dashboard run build`. Run the protected-agent example against a local API using a dedicated SQLite demo database and configured local secrets. Do not claim multi-process or PostgreSQL guarantees from SQLite tests.
