---
role: "fabric-coordinator"
class: workflow
topic: "preread-contributor-rule-detached-head"
description: "read back a contributor's unmerged fabric-branches (or other report-only) change before merge, from a detached copy of its head, against the live checkout"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 333bf9cb5d1dbff1
---

## read back a contributor's unmerged fabric-branches (or other report-only) change before merge, from a detached copy of its head, against the live checkout

A contributor's change to a report-only command can be read back BEFORE it merges: `git worktree add --detach <scratch>/prN <head>`,
run `<scratch>/prN/bin/fabric-branches` (report only, never --sweep: unreviewed code, and the scratch worktree is itself
sweep-eligible) from the live checkout beside the installed one, diff the two reports, and check every newly judged item by a
second road (here: same-subject commit on origin/main). j1190, 2026-12-05: #787's patch-id --verbatim rule landed 18 vs 2,
none lost, 25/25 commits subject-matched; recorded in operator/docs/live-checks/2026-12-05-sweep-landed-rule-readback.md
(supplied onto #787 as 8faf27cef with ADR-022 so record and reader land together). Remove the scratch worktree after:
it is registered in the shared repo and shows in both reports. A report run there takes minutes (gh per kept branch):
background it. My j1190 branch holds a merge commit, so after #787 lands it is NOT swept by the cherry rule: delete it by hand.

*Anchors: `tools/fabric/branches.py::class Landing`*

*Observed 2026-12-05 (fabric-coordinator)*
