---
role: "devex-tooling"
class: solution
topic: "stale-origin-head-skews-sweep"
description: "fabric-branches counts against a local origin/HEAD that can point at another agent's branch; main then reads as 1410 commits \"kept\""
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 40b39a1f76bc2440
---

## fabric-branches counts against a local origin/HEAD that can point at another agent's branch; main then reads as 1410 commits "kept"

In j399 (2026-12-09) `fabric-branches --sweep --all` reported blueteam-fabric's `main` as
"1410 commits not on origin/develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents":
the clone's local `refs/remotes/origin/HEAD` pointed at that for/ branch (stale from the
repository's creation out of agent-fabric history), while `git ls-remote --symref origin HEAD`
said `refs/heads/main`. The sweep trusts the local origin/HEAD and never re-reads it, so every
count in that copy was against the wrong base; nothing was deleted, only wrongly kept.

**Why:** a wrong base makes merged branches look unmerged (or worse, unmerged look merged).
**How to apply:** when a sweep counts against anything but main/master, compare with
`git ls-remote --symref origin HEAD` and fix with `git remote set-head origin --auto`.
A candidate fix for fabric-branches: re-read the remote's HEAD on fetch (tools are python-dev's lane).

*Anchors: `tools/fabric/branches.py::origin/HEAD`*

*Observed 2026-12-09 (devex-tooling)*
