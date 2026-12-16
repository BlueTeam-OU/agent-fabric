---
role: "python-dev"
class: solution
topic: "tests-that-resolve-projects-plant-a-registry-under-the-operator-with-an-id-absent-from-the-live-one"
description: A test of a tool that reads the project registry must plant a fixture registry under AGENT_FABRIC_OPERATOR (not AGENT_FABRIC_ROOT, which is also the engine root) using an id absent from the live registry, or it cannot tell the readers…
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9f3cd7a8dba7813f
---

## A test of a tool that reads the project registry must plant a fixture registry under AGENT_FABRIC_OPERATOR (not AGENT_FABRIC_ROOT, which is also the engine root) using an id absent from the live registry, or it cannot tell the readers apart.

- Pointing AGENT_FABRIC_ROOT at a fixture breaks the tool's own imports; use `write_registry` under AGENT_FABRIC_OPERATOR.
- Use an id the live registry lacks (e.g. `fixture-proj`); with a shared id, live and fixture reads agree and the test passes for the wrong reason. Live-registry reads are what turn the stripped nightly red.
- A timer/unit file riding on the branch makes it a boundary PR.

*Anchors: `tests/test_scheduled_red.py`*

*Observed 2026-12-13 (python-dev)*
