"""Small synchronous SDK for the implemented TRUSTMESH HTTP API."""
import base64
from urllib.parse import quote

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


class TrustmeshClient:
    def __init__(self, base_url: str, timeout: float = 10.0, operator_token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.http = httpx.Client(base_url=self.base_url, timeout=timeout)
        self.access_token: str | None = None
        self.operator_token = operator_token

    @staticmethod
    def public_key_b64(private_key: Ed25519PrivateKey) -> str:
        raw = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return base64.b64encode(raw).decode()

    def register(self, name: str, owner: str, private_key: Ed25519PrivateKey,
                 description: str = "", capabilities: list[str] | None = None) -> dict:
        response = self.http.post("/v1/agents", json={"name": name, "owner": owner,
            "description": description, "capabilities": capabilities or [],
            "public_key_b64": self.public_key_b64(private_key)})
        response.raise_for_status()
        return response.json()

    def authenticate(self, agent_id: str, private_key: Ed25519PrivateKey) -> dict:
        challenge = self.http.post(f"/v1/agents/{quote(agent_id, safe='')}/challenge")
        challenge.raise_for_status()
        challenge_value = challenge.json()["challenge"]
        version = challenge.json()["credential_version"]
        message = f"TRUSTMESH-AUTH-V1\n{agent_id}\n{version}\n{challenge_value}".encode()
        signature = private_key.sign(message)
        response = self.http.post(f"/v1/agents/{quote(agent_id, safe='')}/authenticate",
                                  json={"challenge": challenge_value,
                                        "signature_b64": base64.b64encode(signature).decode()})
        response.raise_for_status()
        result = response.json()
        self.access_token = result["access_token"]
        return result

    def execute(self, resource: str, action: str) -> dict:
        response = self.http.post("/v1/gateway/execute", json={"resource": resource, "action": action},
                                  headers=self._headers())
        response.raise_for_status()
        return response.json()

    def audit_events(self, **filters) -> list[dict]:
        response = self.http.get("/v1/audit-events", params=filters, headers=self._operator_headers())
        response.raise_for_status()
        return response.json()

    def activate_agent(self, agent_id: str) -> dict:
        response = self.http.put(f"/v1/agents/{quote(agent_id, safe='')}/status",
                                 json={"status": "ACTIVE"}, headers=self._operator_headers())
        response.raise_for_status()
        return response.json()

    def create_grant(self, agent_id: str, resource: str, action: str, effect: str = "ALLOW",
                     expires_at: str | None = None) -> dict:
        body = {"agent_id": agent_id, "resource": resource, "action": action, "effect": effect}
        if expires_at is not None:
            body["expires_at"] = expires_at
        response = self.http.post("/v1/grants", json=body, headers=self._operator_headers())
        response.raise_for_status()
        return response.json()

    def rotate_credential(self, agent_id: str, private_key: Ed25519PrivateKey) -> dict:
        response = self.http.put(f"/v1/agents/{quote(agent_id, safe='')}/credential",
                                 json={"public_key_b64": self.public_key_b64(private_key)},
                                 headers=self._operator_headers())
        response.raise_for_status()
        return response.json()

    def _headers(self) -> dict[str, str]:
        if not self.access_token:
            raise RuntimeError("Call authenticate() before using an agent-authenticated endpoint.")
        return {"Authorization": f"Bearer {self.access_token}"}

    def _operator_headers(self) -> dict[str, str]:
        if not self.operator_token:
            raise RuntimeError("Set operator_token to call operator-only TRUSTMESH endpoints.")
        return {"Authorization": f"Bearer {self.operator_token}"}

    def close(self):
        self.http.close()

    def __enter__(self): return self
    def __exit__(self, *_): self.close()
