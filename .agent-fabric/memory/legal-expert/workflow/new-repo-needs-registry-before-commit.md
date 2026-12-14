---
role: "legal-expert"
class: workflow
topic: "new-repo-needs-registry-before-commit"
description: "A just-created repository takes no commits from my job until MY ACCOUNT's control plane has the registry entry; origin/main having it is not enough"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 64eb294f98ecad88
---

## A just-created repository takes no commits from my job until MY ACCOUNT's control plane has the registry entry; origin/main having it is not enough

To move a job to a new repository (`fabric-jobs project <job> <id>`) and commit there, the repository must be in the registry that **this account's installed control plane** reads. Being on agent-fabric origin/main is not enough. Until then, the PreToolUse guard refuses commits outside the job's copy, and `fabric-git-rules` says "no registered repository here".

The registry is operator/projects/registry.json; projects/registry.json is a symlink to it.

**How to check:** grep the exact id, never through `| head`:
`git show origin/main:operator/projects/registry.json | grep -n '"<id>"'`.
On 2026-12-10 I piped the output through `head`, which cut it off before the entry, and I wrongly reported the repository as unregistered.

**If origin/main has it and the account does not:** the fleet upgrade (`fabric-ctl all upgrade fabric`) is the owner's to run. Keep the files uncommitted and block the job on the coordinator's upgrade job.

*Anchors: `operator/projects/registry.json::"gzapi.legal"`*

*Observed 2026-12-09 (legal-expert)*
