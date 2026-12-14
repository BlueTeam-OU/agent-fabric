---
role: "python-dev"
class: workflow
topic: "a-timeout-bound-is-measured-under-load-and-a-retry-proves-nothing-about-render-speed"
description: "Choose a subprocess bound by measuring the child at both light and heavy host load, not by a retry; CPU run-queue load, not locks or network, moved the render time by an order of magnitude"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8db0ecb2798bcd1b
---

## Choose a subprocess bound by measuring the child at both light and heavy host load, not by a retry; CPU run-queue load, not locks or network, moved the render time by an order of magnitude

Render of the roster took 2 s at load 24 but 15-30 s at load 80-87 on 10 cores, and before an earlier speedup 8-14 s at 24-29 and 91-137 s at load 80, so the bound went from 30 s to 120 s. Budgets that sum the bound move with it and an ADR quotes them.

**Why:** a retry of the upgrade proves nothing, since accounts already current skip that step.
**How to apply:** a re-review whose range base is the previous head of a branch that merged main holds main's files; take a full review over origin/main..HEAD instead. env -i runs of the full suite drop XDG_RUNTIME_DIR and fail the harness's own cases. A long-lived daemon imports the constant at start-up, so the first upgrade after a merge may still use the old value.

*Observed 2026-12-13 (python-dev)*
