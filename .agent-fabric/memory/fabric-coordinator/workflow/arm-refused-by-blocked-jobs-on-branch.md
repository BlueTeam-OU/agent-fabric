---
role: "fabric-coordinator"
class: workflow
topic: "arm-refused-by-blocked-jobs-on-branch"
description: "fabric-pr arm refuses while any of my jobs recorded on the PR's branch is blocked; list them by branch and lift each with --defer-job, naming why it is not in the PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cc8448e27ba985bf
---

## fabric-pr arm refuses while any of my jobs recorded on the PR's branch is blocked; list them by branch and lift each with --defer-job, naming why it is not in the PR

#881 (2026-12-14): with every finding judged or deferred, `fabric-pr arm` still refused: "job j107 on
<branch> is blocked". Every job ever worked on the branch keeps it as its `branch:` (j107, j111, j112, j114,
j259, j263 there, all waiting on drains or on the PR itself). The arm passed with one
`--defer-job jNNN "<why it is not in this PR>"` per blocked job.

**How to apply:** before arming, list the blocked jobs on the branch
(`fabric-jobs show <id>` → `branch:`) and put a `--defer-job` for each in the same arm call as the
finding `--defer`s. Related: [[arming-word-dry-run-any-owner]], [[paused-job-on-landed-branch]].

*References: arming-word-dry-run-any-owner, paused-job-on-landed-branch*

*Anchors: `tools/fabric/github/arm.py::--defer-job`*

*Observed 2026-12-14 (fabric-coordinator)*
