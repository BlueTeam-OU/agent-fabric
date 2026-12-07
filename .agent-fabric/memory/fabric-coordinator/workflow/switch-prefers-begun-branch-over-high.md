---
role: "fabric-coordinator"
class: workflow
topic: "switch-prefers-begun-branch-over-high"
description: "bare fabric-jobs switch took a normal job with work begun on its own branch (j1190) over a queued high one riding my open PR (j1287); override = pause it, switch <id>, which then wants a memory"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 29f6a4778ded3cf6
---

## bare fabric-jobs switch took a normal job with work begun on its own branch (j1190) over a queued high one riding my open PR (j1287); override = pause it, switch <id>, which then wants a memory

2026-12-05: j775 was blocked, and bare `fabric-jobs switch` then made j1190 active. j1190 is normal priority and already has its own branch with work begun. That left j1287 waiting, though it is high priority and is the next commit on my open #795 in this same copy.

The choice also cuts against the one-open-PR rule: j1190's branch would become a second PR.

To take the other job:
1. `fabric-jobs pause j1190 "<why>"`
2. `fabric-jobs switch j1287`

The switch refuses until the memory directory has changed during the paused job. Even a job that was active for a minute counts.

How to apply: read which job bare `switch` picked before running its `fabric-fresh`. If a high job rides the open PR in this copy, take that one instead.

Related: [[next-work-rides-the-open-pr]].

Again 2026-12-06: after blocking j1303, bare switch activated j1302 (begun branch, its PR #797 already merged)
over the owner's blocking j1306. Leaving it again then needs a pause with a reason and a memory change counted
under j1302. Always `fabric-jobs switch <id>` when the owner named the next job.

*References: next-work-rides-the-open-pr*

*Observed 2026-12-05 (fabric-coordinator)*
