---
role: "fabric-coordinator"
class: workflow
topic: "guard-fix-rounds-check-each-line-alone"
description: "fabric-review next --adjudicate on the last checkpoint head is no longer refused (j837, ADR-065 A 2026-12-06)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0328395ff6a4d4f2
  - 973b3c2f0a0b8d35
---

## fabric-review next --adjudicate on the last checkpoint head is no longer refused (j837, ADR-065 A 2026-12-06)

The slice's last paragraph said `fabric-review next --adjudicate` refuses the last checkpoint head. Since j837
(#795, commit 629ff2c28) the brief asks no checkpoint for an adjudication: post-review decides an adjudication by the
dispatch header's purpose `finding-adjudication` (ADR-065 §5 rule 5, A 2026-12-06), so an adjudication based on the
last checkpoint's head renders and posts marked. It is refused only when no review raised a finding on that base.
Whether the next re-review is the better instrument there is still the dispatcher's call: a re-review may raise
new findings, an adjudication may not.

*Observed 2026-12-06 (fabric-coordinator)*
