# Architecture decisions

## 001 — Modular monolith

Use one FastAPI process and keep policy pure and separately testable. This reduces operational and consistency complexity while enforcement semantics are young.

## 002 — Pending enrollment and Ed25519 proof

Agent registration stores a public key but cannot authorize it. Operator activation is required. Authentication proves possession with a one-use challenge rather than trusting a self-declared ID.

## 003 — Exact-match policy, deny-first

Match agent/resource/action exactly. Resolve conflicts as deny, then approval, then allow; default deny. Wildcards are omitted to avoid ambiguous scope in the first iteration.

## 004 — Synthetic tool only

Use one fixed in-memory file. This gives a real side-effect boundary and regression-testable executor without granting host filesystem access.

## 005 — SQLite local, PostgreSQL configurable

SQLAlchemy supports both. The current schema bootstrap is development-only; add Alembic before deployment or schema evolution.

## 006 — Admin bearer bootstrap

Use a separately configured shared operator token for the initial local iteration. This is not a user identity system or production admin design. Add scoped admin identities and rotation before shared deployment.

## 007 — Domain-bound, version-bound challenge signatures

Sign a canonical UTF-8 challenge message containing a protocol domain, agent ID, credential version, and server nonce. This prevents cross-agent/protocol confusion and makes outstanding challenges invalid after lifecycle or key changes. Keep challenges independent and one-use; consume only after valid proof.

## 008 — Process-local per-agent serialization

Serialize lifecycle, key rotation, authentication, and gateway execution for a given agent in one process. This closes the demonstrated local TOCTOU race without introducing distributed infrastructure. Multi-worker deployments are unsupported until shared coordination/DB locking is designed and tested.

## 009 — Standard sender-constrained tokens deferred

Current short-lived access tokens are bearer tokens. Do not add a proprietary per-request signature protocol; evaluate DPoP or mTLS as an interoperable follow-up. Until then, use TLS, short TTL, and immediate invalidation on lifecycle/key changes.

## 010 — Unsupported tool operations deny before policy dispatch

The current gateway has one tool operation. Reject other resource/action pairs as audited DENY even if an operator accidentally creates a matching grant. Future tool adapters must register their valid operation schema explicitly.
