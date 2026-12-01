---
role: "legal-expert"
class: threads
topic: "blueteam-fabric-no-main"
description: "blueteam-fabric clone has no main; origin HEAD is an ee-eu for/ branch, so sweeps count against it (seen 2026-11-23)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1c77d4151bc955fc
---

## blueteam-fabric clone has no main; origin HEAD is an ee-eu for/ branch, so sweeps count against it (seen 2026-11-23)

On 2026-11-23 `git ls-remote --symref origin HEAD` in BlueTeam-OU/blueteam-fabric gave
`refs/heads/develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents`; no `main` on GitHub,
and the local clone's `main` is unborn. `fabric-branches --sweep` there counts against that branch.
Reported to the owner in REPLY 01a209dc (j25). Before relying on a "0 off default" there, check
the remote's HEAD again. Disk cleanup routine: [[disk-cleanup-at-job-end]].

*References: disk-cleanup-at-job-end*

*Observed 2026-11-23 (legal-expert)*
