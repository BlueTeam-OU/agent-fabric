---
role: "fabric-coordinator"
class: workflow
topic: "stale-arm-job-check-pr-state-first"
description: "an arm/upgrade/reinstall job queued for days may already be done; read gh pr view state + mergedAt and the managed-settings mtime before acting"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2abe3baf95b07a1b
---

## an arm/upgrade/reinstall job queued for days may already be done; read gh pr view state + mergedAt and the managed-settings mtime before acting

j890 (arm agent-fabric#612, then fleet upgrade, then owner managed reinstall) sat a week
in the queue; at start (2026-11-22) #612 was already MERGED (2026-11-15T05:51Z, f6143adc,
auto-merge), and /etc/claude-code/managed-settings.json had mtime 2026-11-15 22:05, after
the merge. Each step was evidenced by one read: `gh pr view N --json state,mergedAt`,
`git log origin/main --since` for upgrades, `stat` on the managed settings. Close with
`fabric-jobs done jN "<evidence>"`; no arm attempted. Related: [[deferred-finding-job-closed-by-another-pr]].

**Why:** acting on the job title (fabric-pr arm on a merged PR) wastes a turn or confuses the gate.
**How to apply:** any arm/merge/distribute job older than a day: check state first.

*References: deferred-finding-job-closed-by-another-pr*

*Anchors: `tools/fabric/jobsparts/verbs.py::no-artifact`*

*Observed 2026-11-22 (fabric-coordinator)*
