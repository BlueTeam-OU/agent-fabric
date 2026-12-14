---
role: "fabric-coordinator"
class: solution
topic: "arming-commits-read-live"
description: "a repos/*.json commits.* change (min, authorities) is live at merge; fabric-repo-policy apply has nothing to do for it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "settings-blueteam"
    working_copy: "agent-fabric-settings"
derived_from:
  - cf9d1784e1fc22cc
---

## a repos/*.json commits.* change (min, authorities) is live at merge; fabric-repo-policy apply has nothing to do for it

`commits.*` in a settings repo's `repos/<name>.json` is not a GitHub setting:
agent-fabric `tools/fabric/github/arm_policy.py` reads the file through the
GitHub contents API (`repos/<settings>/contents/repos/<name>.json`) at every
`fabric-pr arm`. So it holds from the merge. `fabric-repo-policy plan` after
agent-fabric-settings#14 (2026-11-26, agent-fabric min 1 -> 8) said "GitHub
matches the arming policy" and needed no apply. Only ruleset, method,
auto-merge, checks, signatures and protect need an apply.

The job guard also refuses `fabric-pr arm ... --dry-run` against a repository
that is not the job's working copy, so a read-back on agent-fabric PRs is a
job of its own in that copy. See [[settings-job-check-origin-first]].

*References: settings-job-check-origin-first*

*Anchors: `agent-fabric:tools/fabric/github/arm_policy.py::def fetch_contents_at`*

*Observed 2026-11-26 (fabric-coordinator)*
