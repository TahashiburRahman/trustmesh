# Development log

## 2026-12-29 — Initial local foundation

- Inspected the empty workspace and current ecosystem references.
- Added project-level agent guidance, a repeatable TRUSTMESH workflow, architecture/security/research/design documentation, and a minimal backend.
- Implemented Ed25519 challenge authentication, operator lifecycle and grant controls, policy evaluation, synthetic gateway execution, audit retrieval, and a Python SDK.
- Added security regression coverage for identity, policy, enforcement, and audit behavior.
- Installed requirements; fixed a `StrEnum` inheritance error and corrected the conflict-path test to match the documented approval precedence.
- Removed the default token-signing key so token operations fail closed without a configured key; handled SQLite's naive expiration datetimes in policy evaluation.
- Validation: `python -m pytest -q` — 6 passed (one Starlette/httpx deprecation warning); `python -m compileall -q trustmesh tests` succeeded; `npm --prefix apps/dashboard run build` succeeded; live Uvicorn `/health` returned `{"status":"ok"}`.
- Protected registry, grant, and audit read endpoints with the operator token.
- Added a plain React/Vite dashboard for live agent, permission, and audit operation, plus explicit local CORS origins.
- Made revocation terminal and invalidated existing bearer tokens on every agent status transition via a credential version.

## 2026-12-29 — Second-iteration review and hardening

- GPT ADA was unavailable; only Luna model options were listed. Recorded that fact and completed an independent review rather than claiming an ADA consultation.
- Fixed the Python SDK audit credential mismatch; added separate operator credentials and a complete synthetic protected-agent example.
- Bound Ed25519 challenge signatures to protocol domain, agent ID, and credential version; allowed independent bounded challenges, preserved challenges after invalid proofs, and added one-use replay tests.
- Added operator-controlled key rotation and invalidation; serialized same-agent lifecycle/auth/gateway handling in-process.
- Added minimum operator secret length, API input bounds, invalid tool/action denial, database readiness endpoint, and concurrency/security regression tests.
- Updated architecture, threat model, API spec, roadmap, state, and review/plan documents.
- Final verification: 16 pytest cases passed (with one Starlette/httpx deprecation warning); compileall and dashboard build passed; protected-agent example succeeded against a live local API and retrieved its audit record.
- `gh` auth is available for `TahashiburRahman`; API lookup confirmed `TahashiburRahman/trustmesh` does not exist, so no remote push target is available. Local changes were committed on `main` as `de0bdf8`.
- Added timezone validation for temporary grant expirations and a token length bound; final suite now has 17 passing tests.
- Added Alembic revisions, including safe adoption of complete legacy `create_all` schemas, and removed implicit schema creation from API import. SQLite upgrade/downgrade and legacy row preservation tests pass.
- Re-ran full checks after migrations: 19 pytest cases pass, compileall and dashboard build pass, live liveness/readiness return OK, and the protected-agent example succeeds after migration.
- Migration status is PASS for SQLite clean upgrade/downgrade and legacy `create_all` adoption; PostgreSQL migration behavior remains unverified.
