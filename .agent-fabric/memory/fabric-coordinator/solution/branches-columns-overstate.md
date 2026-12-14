---
role: "fabric-coordinator"
class: solution
topic: "branches-columns-overstate"
description: "fabric-ctl all branches: 'last sweep' is stamped by worktree-only sweeps too, and 'merged' counts every ahead-0 branch; neither says what a full sweep would delete"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - de9cc7f802aaba5c
---

## fabric-ctl all branches: 'last sweep' is stamped by worktree-only sweeps too, and 'merged' counts every ahead-0 branch; neither says what a full sweep would delete

j902 read-back, 2026-12-07: `fabric-ctl all branches` showed 457 "merged" branches (385 on 11-16) while
most copies showed a "last sweep" from today. Both columns overstate:

- `record_sweep(top)` runs at the end of `fabric-branches --sweep` whether or not `branches` was set, so the
  `--sweep --worktrees` that `fabric-jobs switch` runs stamps "last sweep" though it deletes no branch. My
  agent-fabric clone read "swept 2 min ago" with 102 ahead-0 branches; a done job's branch (j1015, upstream
  pruned) was still there.
- `merged` in branches_op is `ahead == 0`. That also counts a queued job's branch sitting at main's tip, which is
  meant to stay.

The figure to quote is the plain `fabric-branches` report's "would delete" lines, read per copy. Comparing
rounds by the `merged` column is meaningless. Related: [[stranded-column-readback]], [[agents-clean-stale-things]].

*References: agents-clean-stale-things, stranded-column-readback*

*Anchors: `tools/fabric/branches.py::record_sweep`, `tools/fabric/control/branches_op.py::_report_one`*

*Observed 2026-12-07 (fabric-coordinator)*
