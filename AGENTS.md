# Repository guidance

TRUSTMESH is security infrastructure for autonomous agents. Prioritize correct enforcement, explicit trust boundaries, testability, and readable explanations over interface polish.

## Working rules

- Read `PROJECT_STATE.md` and the relevant design documents before changing security behavior.
- Fail closed. Authentication or policy errors must not invoke protected operations.
- An agent's claims and declared capabilities are not authorization. Only operator-controlled identity state and policies grant access.
- Keep secrets and sensitive request payloads out of logs, fixtures, examples, and committed files.
- Keep policy evaluation deterministic and independent of HTTP/database code.
- Add or update tests for security logic. For denial paths, assert the protected executor was never called.
- Use synthetic resources only; never expose arbitrary host filesystem access.
- Update `CHANGELOG.md`, `DEVELOPMENT_LOG.md`, and `PROJECT_STATE.md` when completing a milestone.
- Do not claim a check passed unless it was run and its output inspected.

## Local development

See `README.md` for setup and `SKILL.md` for the repository's repeatable implementation workflow. Runtime configuration belongs in environment variables; `.env` files must remain untracked.
