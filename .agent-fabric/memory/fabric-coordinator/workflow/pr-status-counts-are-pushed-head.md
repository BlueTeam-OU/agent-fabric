---
role: "fabric-coordinator"
class: workflow
topic: "pr-status-counts-are-pushed-head"
description: "a PR status in a reply needs \"#N (W work, F fix)\" from fabric-pr gate, which counts the pushed head only — say the local count beside it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0979b1161c666fa4
---

## a PR status in a reply needs "#N (W work, F fix)" from fabric-pr gate, which counts the pushed head only — say the local count beside it

The Stop hook (runtime/claude-code/hooks/pr-counts.py) refuses a reply that states a PR's status without "#N (W work, F fix)" read from `fabric-pr gate <n>` in that project's working copy. The gate reads GitHub's head, so commits not yet pushed are not in it: on 2026-12-12 #871 read 6 work at 87a90b25 while the local branch held a 7th (j233, cc05de1a5).

**Why:** the owner decides whether to arm from the counts; an unpushed commit stated as counted misleads the arming word.
**How to apply:** run `fabric-pr gate <n>` before any PR status line; if local commits are ahead, give both ("6 work pushed, 7 with the local commit"), and push before asking for an arming word.

*Anchors: `runtime/claude-code/hooks/pr-counts.py::fabric-pr gate`*

*Observed 2026-12-12 (fabric-coordinator)*
