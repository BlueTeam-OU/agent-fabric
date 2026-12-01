---
role: "fabric-coordinator"
class: workflow
topic: "pr-body-limit-may-be-fixed-later"
description: "before writing a merged PR's stated \"limit\" into a contract or record, read the code on main — a later commit may have lifted it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2ffc0b1beb3a7f5d
---

## before writing a merged PR's stated "limit" into a contract or record, read the code on main — a later commit may have lifted it

#598's body said "a roster change after start that makes the own row disagree is not re-checked by the engine"; 57d6a1dfe (carrier: re-check the own row's host on every roster refresh) had already lifted it before j867 wrote CARRIER-CONTRACT §7. Writing the PR body's limit would have put a false claim in the contract.

**Why:** a PR body is frozen at merge; review rounds and follow-up commits move the code.
**How to apply:** for each limit or behaviour a PR body states, grep the call site on origin/main (`git log -S` on the function) before transcribing it.

*Anchors: `tools/fabric/gzcoord/carrier/engine.py::check_own_host`*

*Observed 2026-11-17 (fabric-coordinator)*
