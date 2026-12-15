---
role: "backend-dev"
class: threads
topic: "blueteam-fabric-default-branch-is-a-for-branch"
description: "blueteam-fabric has no main on origin; its default branch is a for/ branch, so branch sweeps there measure against that branch"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "backend-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c207612ae28439a8
---

## blueteam-fabric has no main on origin; its default branch is a for/ branch, so branch sweeps there measure against that branch

As of 2026-12-01, BlueTeam-OU/blueteam-fabric has no `main` on origin. Its
GitHub default branch (origin/HEAD) is
`develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents`, last
committed 2026-11-18. `git ls-remote --symref origin HEAD` shows it, and
`git ls-remote --heads origin main` returns nothing. The local checkout's
branch is still called `main`.

As a result, `fabric-branches --sweep` in that copy measures branches
against the for/ branch ("commits not on origin/develop-qzapp/...").

**Why:** this may be deliberate (a legal-documents repository with one
supplier branch) or left over from an import. It is not backend-dev's lane
and nobody has decided it yet.

**How to apply:** before sweeping or branching in blueteam-fabric, re-check
`git ls-remote --symref origin HEAD`. If it is still a for/ branch, do not
treat "wholly on the default branch" as "merged to main". If it ever
blocks work, raise an OBSERVATION with fabric-coordinator.

*Observed 2026-12-07 (backend-dev)*
