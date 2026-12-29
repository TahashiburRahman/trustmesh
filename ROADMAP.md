# Roadmap

## Iteration 1 foundation (implemented locally)

- [x] Modular policy evaluator, agent registry, Ed25519 challenge proof, lifecycle controls.
- [x] Operator grants, deny/approval precedence, protected synthetic execution, decision audit.
- [x] Python HTTP SDK and regression tests.
- [x] Alembic migration workflow with SQLite upgrade/downgrade and legacy-schema adoption tests.
- [ ] PostgreSQL-backed migration verification, production configuration validation, rate limits.
- [x] Access control for registry, grant, and audit reads.
- [ ] Human approval lifecycle and durable approval decisions.
- [ ] Append-only/tamper-evident audit export and retention controls.
- [x] Operator public-key rotation and explicit credential lifecycle endpoint.
- [x] Dashboard connected to actual API data.

## Current: iteration 2 engineering hardening

- [x] Independent challenge concurrency, domain binding, replay prevention, operator key rotation, request bounds, and unsupported-tool denial.
- [x] SDK operator/agent credential separation and synthetic protected-agent example.
- [x] Readiness health check and single-process serialization for same-agent lifecycle and gateway operations.
- [x] Add Alembic migrations; SQLite clean and legacy upgrades are tested.
- [ ] Test migration upgrade/downgrade against PostgreSQL.
- [ ] Select one real agent framework/tool integration and enforce at its pre-execution hook.
- [ ] Replace shared operator secret with scoped operator identities and attributable policy-change audit events.
- [ ] Evaluate standardized sender-constrained token support (DPoP or mTLS); bearer replay remains possible today.
- [ ] Add an external append-only audit sink and execution outcome/idempotency model.
- [ ] Add rate limiting at a documented trusted ingress boundary.
- [ ] Implement durable, reviewer-bound, expiring, one-use human approvals.

## Later, after evidence of need

- MCP and A2A adapters conforming to current official specs.
- SPIFFE/SPIRE integration for workload identity.
- Python SDK packaging, typed errors, retries and async support.
- Additional tool adapters with resource scoping, argument validation and execution isolation.
- Multi-tenant policy model and policy language evaluation.
- Production deployment manifests and operational metrics.

Do not add distributed services or Kubernetes until a concrete deployment requirement justifies them.
