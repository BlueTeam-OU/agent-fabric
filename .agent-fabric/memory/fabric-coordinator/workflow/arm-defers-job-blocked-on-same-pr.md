---
role: "fabric-coordinator"
class: workflow
topic: "arm-defers-job-blocked-on-same-pr"
description: "arm refuses when the branch's own job is blocked on pr:<the PR being armed>; --defer-job it, the wait is the merge"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6f2ca62d76fe6067
---

## arm refuses when the branch's own job is blocked on pr:<the PR being armed>; --defer-job it, the wait is the merge

`fabric-pr arm` refuses a PR whose branch carries a blocked job ("the work it waits on is not in this head")
even when that job's blocker is `pr:<this very PR>` merging, plus a REQUEST reply. Such a wait can never be in
the head, so arm with `--defer-job jN "<waits on #N merging / request reply>"`. Seen 2026-11-18 on #650 (j945):
j794 blocked on pr:#650 + request 01a1ed4e; deferred, armed below the 8-work minimum on the owner's word, merged
on af6c3ecb. Right after the merge `fabric-jobs show j794` still said the pr blocker was "waiting (open)" — the
blocker state is re-checked later, not by the merge. Also: `fabric-jobs done` takes the artifact positionally
(`done j945 owner/repo#N`), no `--evidence`. See [[arming-prs]], [[switch-repoints-blocked-job-branch]].

*References: arming-prs, switch-repoints-blocked-job-branch*

*Observed 2026-11-18 (fabric-coordinator)*
