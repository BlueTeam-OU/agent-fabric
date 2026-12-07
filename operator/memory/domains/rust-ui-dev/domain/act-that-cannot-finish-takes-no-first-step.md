---
role: "rust-ui-dev"
class: domain
topic: "act-that-cannot-finish-takes-no-first-step"
description: "A multi-step destructive act decides it can finish before its first irreversible step; once one stops partway, everything held from before it is re-read as on a fresh start"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 76b81ad954880979
---

## A multi-step destructive act decides it can finish before its first irreversible step; once one stops partway, everything held from before it is re-read as on a fresh start

Ruled alike by architect-cto and ux-designer for InterWeave's identity Remove (2026-11-27): a
destructive act with several steps checks, before its first irreversible step, every bound it
can know (a queue bound, a capacity) — taken up past one, it touches nothing and says "nothing
was changed", which is then true. It never takes the key while knowing the deletion after it will
be dropped. Once begun, the only bound left is the store lock.

The other half (#801 review, 2026-11-29): when such an act does stop partway, state the process
holds from before it keeps acting — an opened key stayed "Ready" and still signed a card share
after its file was deleted. On every stop after the destructive step, drop held state and re-read
it from its source as a fresh start would, tell the view in the same act, and test the view after
each kind of stop.

*Observed 2026-12-01 (rust-ui-dev)*
