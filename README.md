# TRUSTMESH

TRUSTMESH is an open source identity, authorization, and security gateway foundation for autonomous AI agents. This repository is in its second development iteration. The backend enforcement path is the product; the interface and deployment experience are intentionally small.

## Implemented foundation

- Pending agent registration with an Ed25519 public key and operator-controlled activation.
- Independent 60-second challenges signed over a domain, agent ID, and credential version; valid challenges are consumed once and invalid proofs do not consume them.
- Short-lived HMAC bearer tokens, operator-controlled key rotation, and invalidation after lifecycle/credential changes.
- Operator-managed exact-match grants with expiration and revocation. Deny wins, then approval, then allow; no matching grant means deny.
- A gateway that validates resource/action, records its decision before dispatch, and executes only one fixed in-memory synthetic file operation.
- Operator-protected registry, grant, and audit reads; liveness and database readiness endpoints.
- Python SDK with distinct agent/operator credentials and a complete synthetic protected-agent example.
- Basic React/Vite operator dashboard backed by live API data.

This is a development foundation, not production security certification. See [PROJECT_STATE.md](PROJECT_STATE.md) and [THREAT_MODEL.md](THREAT_MODEL.md).

## Run locally

Requires Python 3.11 or newer. SQLite is the local default. PostgreSQL can be selected with `TRUSTMESH_DATABASE_URL`, but PostgreSQL has not yet been validated.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:TRUSTMESH_ADMIN_TOKEN = "replace-with-at-least-32-random-bytes"
$env:TRUSTMESH_SIGNING_KEY = "replace-with-a-different-32-plus-byte-random-secret"
alembic upgrade head
python -m uvicorn trustmesh.api:app --reload
```

The API runs at `http://127.0.0.1:8000`; OpenAPI docs are at `/docs`. Run `alembic upgrade head` before starting the API; readiness fails until the schema exists. Both `TRUSTMESH_ADMIN_TOKEN` and `TRUSTMESH_SIGNING_KEY` need at least 32 bytes. Set separate high-entropy secrets. `/health` checks process liveness; `/health/ready` checks database connectivity and schema availability.

Run the dashboard in another terminal with `cd apps/dashboard`, `npm install`, and `npm run dev`. It defaults to the local API at port 8000. The operator token remains in page memory and is not saved to browser storage. Configure a different API URL with `VITE_TRUSTMESH_API`; configure browser origins with comma-separated exact values in `TRUSTMESH_CORS_ORIGINS`.

## Protected agent example

In a third terminal with the operator token set, run:

```powershell
python -m examples.protected_agent
```

The script generates an in-memory Ed25519 key, registers and activates the agent through separate agent/operator calls, creates one grant for the synthetic demo file, authenticates, executes, and retrieves the decision event. It does not access real files or external services.

`REQUIRE_APPROVAL` is a non-executing decision. There is no approval completion endpoint yet.

## Tests and build

```powershell
python -m pytest -q
python -m compileall -q trustmesh tests examples
alembic upgrade head
npm --prefix apps/dashboard run build
```

## Review and design

- [Independent engineering review](GPT_ADA_REVIEW.md) (GPT ADA was unavailable in the environment)
- [Improvement plan](IMPROVEMENT_PLAN.md)
- [Architecture](ARCHITECTURE.md)
- [Threat model](THREAT_MODEL.md)
- [Security design](SECURITY_DESIGN.md)
- [Research notes](RESEARCH.md)
- [Database design](DATABASE_DESIGN.md)
- [API specification](API_SPECIFICATION.md)
- [Roadmap](ROADMAP.md)
- [Security reporting](SECURITY.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).
