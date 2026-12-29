# Contributing

Start with `AGENTS.md`, `PROJECT_STATE.md`, `ARCHITECTURE.md`, and `THREAT_MODEL.md`. Keep changes focused and update the state and changelog when a milestone changes.

Security changes should include tests for expected outcomes and failure paths. For any protected operation, prove that deny and approval decisions do not invoke the executor. Never add real credentials, private keys, customer data, or unrestricted filesystem/network tools to examples.

Run `python -m pytest -q` before describing tests as passing. Report exact commands and known failures. Do not claim security certification or production readiness.
