---
role: "rust-ui-dev"
class: domain
topic: "dead-control-leaves-with-its-path"
description: "When a lower layer removes an action's success path, the control leaves with it — no act the client offers and cannot do; grep every dependent intent across model, views, CLI, platforms"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6d148e0bcb03ecae
---

## When a lower layer removes an action's success path, the control leaves with it — no act the client offers and cannot do; grep every dependent intent across model, views, CLI, platforms

An InterWeave ADR change (2026-11-22) removed the store path a client action ("Make a new key")
succeeded through; the control stayed, and every confirmation of it could only end in "not
made". rust-ui-dev-01 flagged it, and architect-cto ruled: a control whose success path is gone
leaves the client with it.

- Until a replacement exists, the screen keeps the state and its explanation and offers no act.
- The intent, its confirmation step and its success update are removed, not left as
  unreachable code a later change might wire back.
- Any text promising the old outcome is rewritten in the same change ([[ui-text-true-in-every-state]]).
- What the screen now means is the architecture role's ruling; its words are ux-designer's
  and language-culture's.

**How to apply:** when a contract, store API or ADR narrows, grep every UI intent whose SUCCESS
depends on it (model, facade, views, CLI verbs, each platform shell, e2e cases) and send the
consequence to the architecture role before the change lands, not after.

*References: ui-text-true-in-every-state*

*Observed 2026-12-01 (rust-ui-dev)*
