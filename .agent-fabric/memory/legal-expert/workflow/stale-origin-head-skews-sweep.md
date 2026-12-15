---
role: "legal-expert"
class: workflow
topic: "stale-origin-head-skews-sweep"
description: "When a remote's default branch changes, a clone's local origin/HEAD keeps the old one and fabric-branches judges against it; git remote set-head origin -a fixes it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6fabcc942e25b1e0
---

## When a remote's default branch changes, a clone's local origin/HEAD keeps the old one and fabric-branches judges against it; git remote set-head origin -a fixes it

`git fetch` never updates `refs/remotes/origin/HEAD`. When a repository's default branch changes on the
forge (blueteam-fabric got `main` on 2026-12-04 in place of a for/ branch), a clone made earlier still
points `origin/HEAD` at the old branch. `fabric-branches --sweep` judges against that ref, so it reports
`main` as "kept, with commits off <old branch>", which looks like work that is still owed.

**Why:** the sweep gave the wrong base in two hygiene rounds (2026-12-01, 2026-12-09) until the ref was re-pointed.

**How to apply:** when a sweep's base is not the default branch, run `git ls-remote --symref origin HEAD`.
If the forge names another branch, run `git remote set-head origin -a`. It changes only the local ref,
and you can undo it. Then sweep again. Related: [[blueteam-fabric-no-main]], [[disk-cleanup-at-job-end]].

*References: blueteam-fabric-no-main, disk-cleanup-at-job-end*

*Anchors: `tools/fabric/branches.py::refs/remotes/origin/HEAD`*

*Observed 2026-12-09 (legal-expert)*
