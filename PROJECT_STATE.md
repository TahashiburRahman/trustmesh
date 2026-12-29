# Project state

Updated: 2026-12-29

## Phase and milestone

Phase: second development iteration. Milestone: independent review findings addressed where selected; implementation, tests, UI build, and protected-agent example verified locally.

## Review status

GPT ADA was unavailable in the environment; only GPT-6 Luna and GPT-5.6 Luna were listed. No ADA consultation is claimed. `GPT_ADA_REVIEW.md` records the independent review. `gh` authentication is available for `TahashiburRahman`, but `TahashiburRahman/trustmesh` does not exist and no local Git remote was present. Local verified work is committed; no GitHub push was possible without the requested existing repository.

## Implemented

- Pending Ed25519 identity registration and domain/agent/version-bound challenge proof.
- Multiple bounded, expiring challenges; failed proof does not consume a challenge; successful proof is one-use and concurrency-tested.
- Short-lived HMAC bearer tokens; operator-controlled public-key rotation; lifecycle/key changes invalidate old tokens; revoked credentials cannot be restored.
- Operator token minimum length enforcement, authenticated registry/grant/audit APIs, separate agent/operator SDK credentials.
- Alembic schema revisions, tested clean upgrade/downgrade and adoption of the complete legacy `create_all` schema without dropping its agent rows.
- Deterministic exact-match policy, deny > approval > allow, expiry/revocation, unsupported operation denial, and commit-audit-before-execute behavior.
- Same-agent gateway/lifecycle/auth serialization within one process; DB readiness endpoint.
- Synthetic protected-agent example, React/Vite live dashboard, review and improvement plan, updated architecture/security/API documentation.

## Known limitations

- `REQUIRE_APPROVAL` has no completion workflow and never executes.
- Agent access tokens are bearer tokens and can be replayed if stolen before expiry. DPoP/mTLS is deferred.
- Locks/challenge state are process-local; multiple workers/replicas are unsupported. Registration/challenge rate limiting is not implemented.
- Operator auth is a shared bearer secret; policy mutations are not separately audited.
- Audit rows are mutable by the DB owner; tool execution outcomes/idempotency are not recorded.
- PostgreSQL migrations/runtime are unverified; no real tool/framework adapter, external immutable audit sink, CI workflow, or production deployment.
- No existing GitHub repository was found for the authenticated account, so nothing was pushed.

## Tests and checks executed

- `python -m pytest -q` — 19 passed. One Starlette deprecation warning reports the current `httpx` TestClient integration.
- `python -m alembic upgrade head` — succeeded on the existing legacy SQLite database; `alembic current` reported `0002_credential_version (head)` and the existing agent table was preserved.
- Migration tests verified clean SQLite upgrade/downgrade and legacy schema adoption with row preservation.
- `python -m compileall -q trustmesh tests examples` — passed.
- `npm --prefix apps/dashboard run build` — passed.
- Started Uvicorn against a dedicated local SQLite DB and ran `python -m examples.protected_agent` — agent registered, activated, granted, authenticated, executed the synthetic read, and retrieved its audit event.

## Next exact task

Choose/confirm the intended GitHub repository owner/name and add that verified remote. Then test these migrations against PostgreSQL, including the credential-version schema and legacy adoption behavior, before considering a multi-worker deployment.
