---
role: "python-dev"
class: workflow
topic: "reply-stating-pr-status-needs-gate-counts"
description: "A report that states a PR must give \"#N (W work, F fix)\" taken from fabric-pr gate, or the Stop hook blocks the reply."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8c2a087f004b19cc
---

## A report that states a PR must give "#N (W work, F fix)" taken from fabric-pr gate, or the Stop hook blocks the reply.

Run `fabric-pr gate` before writing a final message that mentions a PR, and quote its counts. Local `tests/run.sh all` reds under the session env (test_run) go green via `tests/stripped_run.py`; timing asserts fail under load.

*Observed 2026-12-13 (python-dev)*
