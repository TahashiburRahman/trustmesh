"""End-to-end local demo using a synthetic resource only."""
import os

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from trustmesh.sdk import TrustmeshClient


def main() -> None:
    operator_token = os.getenv("TRUSTMESH_ADMIN_TOKEN")
    if not operator_token:
        raise SystemExit("Set TRUSTMESH_ADMIN_TOKEN to an operator token for the local demo.")
    base_url = os.getenv("TRUSTMESH_API_URL", "http://127.0.0.1:8000")

    private_key = Ed25519PrivateKey.generate()
    with TrustmeshClient(base_url, operator_token=operator_token) as client:
        agent = client.register("protected-agent-example", "local-demo", private_key,
                                capabilities=["read demo file"])
        agent_id = agent["agent_id"]
        client.activate_agent(agent_id)
        client.create_grant(agent_id, "demo://welcome.txt", "read", effect="ALLOW")
        client.authenticate(agent_id, private_key)
        print("Protected result:", client.execute("demo://welcome.txt", "read"))
        print("Recorded decisions:", client.audit_events(agent_id=agent_id))


if __name__ == "__main__":
    main()
