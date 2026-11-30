---
role: "fabric-coordinator"
class: workflow
topic: "review-brief-by-file"
description: "a long fabric-review next brief (30-70 KB) can be handed to the code-review dispatch as a file to read; the guard checks shape, not prompt"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d71ec7e66ae248bc
---

## a long fabric-review next brief (30-70 KB) can be handed to the code-review dispatch as a file to read; the guard checks shape, not prompt

On #728 (2026-11-29), `fabric-review next --pr` rendered re-review briefs of 73 KB and 29 KB, most of it the re-review diff. I dispatched code-review (model fable, no isolation) with a short prompt: read the rendered file whole, follow it as the brief, and copy its dispatch block verbatim into the report. Both reports came back in the right shape, and `fabric-pr post-review` accepted them on the head. This avoids retyping drift ([[rereview-brief-retyped-by-hand-drifts]]). It departs from "the rendered brief, verbatim" in the bin/fabric-review usage, so say it when reporting.

*References: rereview-brief-retyped-by-hand-drifts*

*Observed 2026-11-29 (fabric-coordinator)*
