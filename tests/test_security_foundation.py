import base64
from concurrent.futures import ThreadPoolExecutor
import os
import httpx

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ADMIN_TOKEN = "test-admin-secret-with-at-least-32-bytes"
os.environ["TRUSTMESH_ADMIN_TOKEN"] = ADMIN_TOKEN
os.environ["TRUSTMESH_SIGNING_KEY"] = "test-signing-key-with-at-least-32-bytes"

from trustmesh import api
from trustmesh.db import Base
from trustmesh.policy import Decision, Grant, Request, evaluate


@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    def override_db():
        db = sessions()
        try: yield db
        finally: db.close()
    api.app.dependency_overrides[api.db_session] = override_db
    api._challenges.clear()
    monkeypatch.setenv("TRUSTMESH_ADMIN_TOKEN", ADMIN_TOKEN)
    monkeypatch.setenv("TRUSTMESH_SIGNING_KEY", "test-signing-key-with-at-least-32-bytes")
    with TestClient(api.app) as test_client: yield test_client
    api.app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register(client, name="agent-test"):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    response = client.post("/v1/agents", json={"name": name, "owner": "tests",
                         "public_key_b64": base64.b64encode(public).decode()})
    assert response.status_code == 201
    return response.json()["agent_id"], key


def activate(client, agent_id):
    return client.put(f"/v1/agents/{agent_id}/status", headers={"Authorization": f"Bearer {ADMIN_TOKEN}"},
                      json={"status": "ACTIVE"})


def authenticate(client, agent_id, key):
    response = client.post(f"/v1/agents/{agent_id}/challenge").json()
    challenge = response["challenge"]
    message = f"TRUSTMESH-AUTH-V1\n{agent_id}\n{response['credential_version']}\n{challenge}".encode()
    signature = base64.b64encode(key.sign(message)).decode()
    return client.post(f"/v1/agents/{agent_id}/authenticate",
                       json={"challenge": challenge, "signature_b64": signature})


def test_registration_requires_operator_activation_and_proof_of_key(client):
    agent_id, key = register(client)
    assert client.get("/v1/agents").status_code == 401
    assert client.get("/v1/agents", headers={"Authorization": f"Bearer {ADMIN_TOKEN}"}).status_code == 200
    assert client.post(f"/v1/agents/{agent_id}/challenge").status_code == 401
    activate(client, agent_id)
    assert authenticate(client, agent_id, Ed25519PrivateKey.generate()).status_code == 401
    assert authenticate(client, agent_id, key).status_code == 200


def test_policy_expiration_revocation_and_conflict_fail_closed():
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    base = Grant("a", "r", "read", Decision.ALLOW, "allow")
    request = Request("a", "r", "read", now, True)
    assert evaluate(request, [base]).decision == Decision.ALLOW
    expired = Grant("a", "r", "read", Decision.ALLOW, "expired", now - timedelta(seconds=1))
    revoked = Grant("a", "r", "read", Decision.ALLOW, "revoked", revoked=True)
    assert evaluate(request, [expired, revoked]).decision == Decision.DENY
    deny = Grant("a", "r", "read", Decision.DENY, "deny")
    assert evaluate(request, [base, deny]).decision == Decision.DENY
    approval = Grant("a", "r", "read", Decision.REQUIRE_APPROVAL, "approval")
    assert evaluate(request, [base, approval]).decision == Decision.REQUIRE_APPROVAL
    assert evaluate(Request("a", "r", "read", now, False), [base]).decision == Decision.DENY


def test_sqlite_expiring_grant_is_checked_at_request_time(client):
    from datetime import datetime, timedelta, timezone
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW",
        "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat()})
    response = client.post("/v1/gateway/execute", headers={"Authorization": f"Bearer {token}"},
                           json={"resource": "demo://welcome.txt", "action": "read"})
    assert response.json()["decision"] == "ALLOW"


def test_grant_expiration_requires_timezone_instead_of_server_error(client):
    agent_id, _ = register(client)
    response = client.post("/v1/grants", headers={"Authorization": f"Bearer {ADMIN_TOKEN}"}, json={
        "agent_id": agent_id, "resource": "demo://welcome.txt", "action": "read",
        "effect": "ALLOW", "expires_at": "2027-01-01T00:00:00"})
    assert response.status_code == 422


def test_denied_and_approval_requests_never_call_executor(client, monkeypatch):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    called = []
    monkeypatch.setattr(api, "synthetic_read", lambda *args: called.append(args) or {"content": "secret"})
    headers = {"Authorization": f"Bearer {token}"}
    denied = client.post("/v1/gateway/execute", headers=headers,
                         json={"resource": "demo://welcome.txt", "action": "read"})
    assert denied.status_code == 200 and denied.json()["decision"] == "DENY"
    assert called == []
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    approval_id = client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "REQUIRE_APPROVAL"})
    approval_id = approval_id.json()["policy_id"]
    pending = client.post("/v1/gateway/execute", headers=headers,
                          json={"resource": "demo://welcome.txt", "action": "read"})
    assert pending.json()["decision"] == "REQUIRE_APPROVAL"
    assert called == []
    client.delete(f"/v1/grants/{approval_id}", headers=admin)
    client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW"})
    allowed = client.post("/v1/gateway/execute", headers=headers,
                          json={"resource": "demo://welcome.txt", "action": "read"})
    assert allowed.json()["decision"] == "ALLOW"
    assert len(called) == 1


def test_suspension_invalidates_existing_tokens_and_audit_has_no_payload(client):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/v1/gateway/execute", headers=headers,
                json={"resource": "demo://welcome.txt", "action": "read"})
    events = client.get("/v1/audit-events", params={"agent_id": agent_id},
                        headers={"Authorization": f"Bearer {ADMIN_TOKEN}"}).json()
    assert len(events) == 1 and events[0]["decision"] == "DENY"
    assert "content" not in events[0] and "signature" not in str(events[0]).lower()
    activate(client, agent_id)
    client.put(f"/v1/agents/{agent_id}/status", headers={"Authorization": f"Bearer {ADMIN_TOKEN}"},
               json={"status": "SUSPENDED"})
    assert client.post("/v1/gateway/execute", headers=headers,
                       json={"resource": "demo://welcome.txt", "action": "read"}).status_code == 401
    activate(client, agent_id)
    assert client.post("/v1/gateway/execute", headers=headers,
                       json={"resource": "demo://welcome.txt", "action": "read"}).status_code == 401


def test_revoked_agent_cannot_be_reactivated(client):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    assert client.put(f"/v1/agents/{agent_id}/status", headers=admin,
                      json={"status": "REVOKED"}).status_code == 200
    assert client.put(f"/v1/agents/{agent_id}/status", headers=admin,
                      json={"status": "ACTIVE"}).status_code == 409
    assert client.post("/v1/gateway/execute", headers={"Authorization": f"Bearer {token}"},
                       json={"resource": "demo://welcome.txt", "action": "read"}).status_code == 401


def test_auth_challenge_is_domain_bound_single_use_and_bad_proof_does_not_consume(client):
    agent_id, key = register(client)
    activate(client, agent_id)
    challenge = client.post(f"/v1/agents/{agent_id}/challenge").json()
    message = f"TRUSTMESH-AUTH-V1\n{agent_id}\n{challenge['credential_version']}\n{challenge['challenge']}".encode()
    wrong = base64.b64encode(Ed25519PrivateKey.generate().sign(message)).decode()
    path = f"/v1/agents/{agent_id}/authenticate"
    assert client.post(path, json={"challenge": challenge["challenge"], "signature_b64": wrong}).status_code == 401
    valid = base64.b64encode(key.sign(message)).decode()
    payload = {"challenge": challenge["challenge"], "signature_b64": valid}
    assert client.post(path, json=payload).status_code == 200
    assert client.post(path, json=payload).status_code == 401


def test_concurrent_replay_has_exactly_one_authentication_success(client):
    agent_id, key = register(client)
    activate(client, agent_id)
    challenge = client.post(f"/v1/agents/{agent_id}/challenge").json()
    message = f"TRUSTMESH-AUTH-V1\n{agent_id}\n{challenge['credential_version']}\n{challenge['challenge']}".encode()
    payload = {"challenge": challenge["challenge"], "signature_b64": base64.b64encode(key.sign(message)).decode()}
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(f"/v1/agents/{agent_id}/authenticate", json=payload), range(2)))
    assert sorted(response.status_code for response in responses) == [200, 401]


def test_identity_cannot_be_forged_by_another_registered_agent(client):
    agent_a, key_a = register(client, "agent-a")
    agent_b, key_b = register(client, "agent-b")
    activate(client, agent_a); activate(client, agent_b)
    challenge = client.post(f"/v1/agents/{agent_b}/challenge").json()
    message = f"TRUSTMESH-AUTH-V1\n{agent_b}\n{challenge['credential_version']}\n{challenge['challenge']}".encode()
    path = f"/v1/agents/{agent_b}/authenticate"
    forged = {"challenge": challenge["challenge"], "signature_b64": base64.b64encode(key_a.sign(message)).decode()}
    assert client.post(path, json=forged).status_code == 401
    valid = {"challenge": challenge["challenge"], "signature_b64": base64.b64encode(key_b.sign(message)).decode()}
    assert client.post(path, json=valid).status_code == 200


def test_key_rotation_invalidates_old_token_and_old_key(client):
    agent_id, old_key = register(client)
    activate(client, agent_id)
    old_token = authenticate(client, agent_id, old_key).json()["access_token"]
    new_key = Ed25519PrivateKey.generate()
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    rotated = client.put(f"/v1/agents/{agent_id}/credential", headers=admin,
                         json={"public_key_b64": base64.b64encode(new_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()})
    assert rotated.status_code == 200
    old_headers = {"Authorization": f"Bearer {old_token}"}
    assert client.post("/v1/gateway/execute", headers=old_headers,
                       json={"resource": "demo://welcome.txt", "action": "read"}).status_code == 401
    assert authenticate(client, agent_id, old_key).status_code == 401
    assert authenticate(client, agent_id, new_key).status_code == 200


def test_expired_token_and_agent_permission_escalation_are_denied(client, monkeypatch):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    denied = client.post("/v1/grants", headers={"Authorization": f"Bearer {token}"}, json={
        "agent_id": agent_id, "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW"})
    assert denied.status_code == 401
    monkeypatch.setattr(api, "_TOKEN_TTL", -1)
    expired = api.token_for(agent_id, 1)
    assert client.post("/v1/gateway/execute", headers={"Authorization": f"Bearer {expired}"},
                       json={"resource": "demo://welcome.txt", "action": "read"}).status_code == 401
    assert client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW"}).status_code == 201


def test_invalid_resource_is_audited_deny_and_never_executes(client, monkeypatch):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "file:///windows/system.ini", "action": "read", "effect": "ALLOW"})
    called = []
    monkeypatch.setattr(api, "synthetic_read", lambda *args: called.append(args))
    response = client.post("/v1/gateway/execute", headers={"Authorization": f"Bearer {token}"},
                           json={"resource": "file:///windows/system.ini", "action": "read"})
    assert response.json()["decision"] == "DENY"
    assert called == []


def test_sdk_audit_uses_operator_credentials():
    seen = []
    def handler(request):
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json=[])
    from trustmesh.sdk import TrustmeshClient
    sdk = TrustmeshClient("http://trustmesh.test", operator_token="operator-secret")
    sdk.http.close()
    sdk.http = httpx.Client(base_url="http://trustmesh.test", transport=httpx.MockTransport(handler))
    assert sdk.audit_events() == []
    assert seen == ["Bearer operator-secret"]
    sdk.close()


def test_concurrent_gateway_requests_are_serialized_and_all_audited(client):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW"})
    headers = {"Authorization": f"Bearer {token}"}
    def request_one(_):
        return client.post("/v1/gateway/execute", headers=headers,
                           json={"resource": "demo://welcome.txt", "action": "read"})
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(request_one, range(20)))
    assert all(response.status_code == 200 and response.json()["decision"] == "ALLOW" for response in responses)
    events = client.get("/v1/audit-events", params={"agent_id": agent_id}, headers=admin).json()
    assert len(events) == 20


def test_health_readiness_reports_database_available(client):
    response = client.get("/health/ready")
    assert response.status_code == 200 and response.json() == {"status": "ready"}


def test_audit_commit_failure_blocks_protected_execution(client, monkeypatch):
    agent_id, key = register(client)
    activate(client, agent_id)
    token = authenticate(client, agent_id, key).json()["access_token"]
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    client.post("/v1/grants", headers=admin, json={"agent_id": agent_id,
        "resource": "demo://welcome.txt", "action": "read", "effect": "ALLOW"})
    called = []
    monkeypatch.setattr(api, "synthetic_read", lambda *args: called.append(args))

    class FailingCommit:
        def __init__(self, session): self.session = session
        def __getattr__(self, name): return getattr(self.session, name)
        def commit(self): raise RuntimeError("simulated audit storage failure")

    original_dependency = api.app.dependency_overrides[api.db_session]
    def broken_db():
        original_generator = original_dependency()
        db = next(original_generator)
        try: yield FailingCommit(db)
        finally:
            try: next(original_generator)
            except StopIteration: pass

    api.app.dependency_overrides[api.db_session] = broken_db
    with TestClient(api.app, raise_server_exceptions=False) as isolated:
        response = isolated.post("/v1/gateway/execute", headers={"Authorization": f"Bearer {token}"},
                                 json={"resource": "demo://welcome.txt", "action": "read"})
    assert response.status_code == 500
    assert called == []
