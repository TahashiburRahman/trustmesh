# Research notes

Research checked on 2026-12-29. Protocols evolve; re-check primary specifications when implementing adapters. This is a practical baseline, not an exhaustive ecosystem survey.

## Findings and implications

- **OWASP Top 10 for Agentic Applications (2026):** the current taxonomy includes agent goal hijack, tool misuse, identity/privilege abuse, supply-chain vulnerabilities, unexpected code execution, memory/context poisoning, insecure inter-agent communication, cascading failures, human-agent trust exploitation, and rogue agents. TRUSTMESH's current scope most directly addresses identity/privilege abuse and tool authorization. It does not mitigate prompt injection or agent reasoning failures by itself. [OWASP GenAI Security Project](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)
- **MCP authorization:** HTTP transport authorization is an OAuth-based protocol boundary; MCP authorization is optional and transport-specific. TRUSTMESH should be an enforcement/authorization service or adapter and must not invent an incompatible MCP token flow. [MCP Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- **A2A:** use A2A's official authentication and security mechanisms for agent-to-agent transport. A2A identity and transport authentication do not replace application-level authorization of each tool/resource operation. [A2A specification](https://google.github.io/A2A/specification/)
- **SPIFFE/SPIRE:** SPIFFE defines portable workload identity documents and trust bundles; SPIRE provides an implementation and attestation. This is a stronger future integration path for deployed workload identity than treating an agent name as cryptographic proof. TRUSTMESH currently uses application-managed Ed25519 keys and is not SPIFFE-compatible. [SPIFFE Workload API](https://spiffe.io/docs/latest/spiffe-specs/spiffe_workload_api/), [SPIFFE concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
- **OAuth 2.0:** use established OAuth security best practices for delegated user/resource authorization and token acquisition. The current local operator token is deliberately a bootstrap mechanism, not a general OAuth authorization server. [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)
- **Sender-constrained tokens:** OAuth Security BCP recommends sender-constraining access tokens where feasible to reduce replay of stolen bearer credentials. DPoP is specified by [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html), and mTLS token binding by [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html). The current TRUSTMESH HMAC token is not sender-constrained; a future integration should use one of these standards instead of inventing a second request-signature protocol.
- **Agent pre-execution controls:** OWASP recommends checking tool calls at an enforcement hook outside the model and recording structured decision information. The current gateway provides this invariant only for its synthetic example; it is not connected to a real agent framework. [OWASP AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)

## Existing solutions and contribution boundary

Identity issuance, workload attestation, transport authentication, and OAuth delegation are already addressed by standards and implementations such as SPIFFE/SPIRE and OAuth servers. Agent frameworks and gateways also provide tool hooks, but integrations and policy semantics vary. TRUSTMESH should contribute an understandable vendor-neutral decision and enforcement boundary, audit model, and adapters that compose with these systems. No novelty or security superiority claim is made.

## Research gaps

Before production integration, compare maintained agent security gateways and policy engines in a scoped evidence matrix; inspect the current A2A security section and MCP authorization release; and decide whether policy language (for example Cedar or OPA/Rego) is needed. The first iteration uses exact-match deterministic grants to keep semantics reviewable.
