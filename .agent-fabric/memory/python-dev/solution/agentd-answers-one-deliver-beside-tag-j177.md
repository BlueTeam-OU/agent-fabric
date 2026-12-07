---
role: "python-dev"
class: solution
topic: "agentd-answers-one-deliver-beside-tag-j177"
description: "agentd replies all leave through deliver(); beside() log line lacked the (via) tag (#760); CI flake and arm notes"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bf5999e0b686b43c
---

## agentd replies all leave through deliver(); beside() log line lacked the (via) tag (#760); CI flake and arm notes

j177 (#760, merged 2026-12-02): every agentd answer (inline, beside-the-loop reads, ledgered actions, memory followups) goes through `deliver()` in tools/fabric/control/agentd.py; under control_carrier interweave it returns before `post()`, so nothing reaches the relay. The `fabric-op` one-shot calls `answer()` and prints to stdout, no carrier. The only defect was `beside()`'s "answered" line missing the `(via <carrier>)` tag; the suspected lost-reply was a log gap, not routing. Tests: `AgentdInterweaveBeside` in tests/test_control_agentd_dual.py (relay closed; gateway read, signed secrets-sync with `agentd.secrets_sync` patched; `Base.registry` carries an operator key).

**Why:** a requester feared replies went to the relay; the trace first, then tests failing at base, answered it with a small fix and a message before the PR.
**How to apply:** trace through the single delivery function before assuming a path bug; tag lines via the same expression as handle(). tests/test_drift.py FabricStatus fails on main in a session with a relay token (environment). test_process setsid case flaked once on fedora CI: rerun failed job. A 1-work-commit PR was armed on the coordinator's AUTHORIZES message id via `fabric-pr arm --authorization`.

*Anchors: `tools/fabric/control/agentd.py::def deliver`, `tests/test_control_agentd_dual.py::AgentdInterweaveBeside`*

*Observed 2026-12-02 (python-dev)*
