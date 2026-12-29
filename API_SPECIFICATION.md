# API specification (iteration 1)

All paths are prefixed `/v1`. JSON errors follow FastAPI's standard error shape. Agent tokens use `Authorization: Bearer <token>`. Operator actions require `Authorization: Bearer <TRUSTMESH_ADMIN_TOKEN>` with at least 32 bytes configured.

| Method/path | Access | Purpose |
|---|---|---|
| `GET /health` | public | Process liveness |
| `GET /health/ready` | public | Database readiness |
| `POST /agents` | public | Register Ed25519 key; returns pending agent ID |
| `GET /agents` / `GET /agents/{id}` | operator | Read registry metadata |
| `POST /agents/{id}/challenge` | active agent ID | Get independent one-use 60-second challenge, bound to agent and credential version |
| `POST /agents/{id}/authenticate` | signed challenge | Exchange domain-separated Ed25519 proof for short-lived bearer token |
| `PUT /agents/{id}/status` | operator | Activate, suspend, or revoke agent |
| `PUT /agents/{id}/credential` | operator | Replace Ed25519 public key and invalidate existing tokens |
| `POST /grants` | operator | Create exact-match grant or deny/approval rule |
| `GET /grants` | operator | List rules |
| `DELETE /grants/{policy_id}` | operator | Revoke a grant |
| `POST /gateway/execute` | active agent token | Evaluate and optionally execute fixed demo tool |
| `GET /audit-events` | operator | Filter by `agent_id` and/or `decision`; `limit` 1–200, `offset` ≥0 |

Gateway request: `{"resource":"demo://welcome.txt","action":"read"}`. Response always includes `decision`, `reason`, `policy_id`, and `correlation_id`; it includes `result` only on `ALLOW`. `REQUIRE_APPROVAL` has no approval completion endpoint and does not execute.

Challenge authentication returns a random `challenge` and `credential_version`. The agent signs the UTF-8 bytes of `TRUSTMESH-AUTH-V1\n{agent_id}\n{credential_version}\n{challenge}` with its registered Ed25519 private key, then posts both `challenge` and base64 `signature_b64` to authenticate. Each challenge expires after 60 seconds and is accepted once after a valid signature.

This document reflects the current code. Registration and health are public; registry, grant, audit reads, and lifecycle/policy changes require operator authentication. Agent bearer tokens remain replayable if stolen before expiry; use TLS and restrict network access.
