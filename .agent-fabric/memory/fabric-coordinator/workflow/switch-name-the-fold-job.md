---
role: "fabric-coordinator"
class: workflow
topic: "switch-name-the-fold-job"
description: "bare fabric-jobs switch can pick an unrelated job on a new branch over a fold job that rides the current one; name it (switch j<n>)"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 76356d988e7f1b30
---

## bare fabric-jobs switch can pick an unrelated job on a new branch over a fold job that rides the current one; name it (switch j<n>)

2026-11-21, j718: after blocking j718 on two translation REQUESTs, bare `fabric-jobs switch` picked j722 (a settings-repo sweep) and cut it a new branch off main, although j1010 (fold the ru supply onto j718's branch) was queued at high. Switch then marks the picked job active, and leaving it costs a pause with a reason and a memory change.

Also: blocking the session's job ends its right to commit (ADR-037 rule 3): fold a supply that has already arrived *before* blocking, or queue the fold as a job.

**How to apply:** when the next work is a fold or a commit onto the branch you stand on, run `fabric-jobs switch j<n>` with that job's id, never bare switch. Related: [[next-work-rides-the-open-pr]], [[jobs-and-switching]].

*References: jobs-and-switching, next-work-rides-the-open-pr*

*Observed 2026-11-21 (fabric-coordinator)*
