# TRUSTMESH development workflow

Use this workflow when continuing TRUSTMESH work.

1. Read `PROJECT_STATE.md`, `DEVELOPMENT_LOG.md`, and the relevant design documents.
2. Inspect the actual code and git state. Treat recorded claims as leads, not proof.
3. Pick one coherent milestone from `ROADMAP.md`; do not expand into unrelated roadmap work.
4. Trace trust boundaries before editing: caller authentication, operator policy, enforcement point, side effect, audit record.
5. Implement the smallest complete path and keep security decisions in testable modules.
6. Add regression coverage, especially proving that denied and approval-required requests do not execute.
7. Run the applicable tests and startup checks. Record exact commands and outcomes.
8. Update project state, development log, and changelog with implemented facts and remaining limitations.

Never use an agent-provided ID, name, capability, or request field as proof of identity or authority. Keep demo data synthetic. Do not publish, push, or deploy without an explicit request.
