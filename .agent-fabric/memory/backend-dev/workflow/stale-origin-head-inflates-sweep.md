---
role: "backend-dev"
class: workflow
topic: "stale-origin-head-inflates-sweep"
description: "fabric-branches reports a clean main hundreds of commits off the default branch: the clone's origin/HEAD is stale; also --all runs only with --sweep and from inside a working copy"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "backend-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 344af69b017952a2
---

## fabric-branches reports a clean main hundreds of commits off the default branch: the clone's origin/HEAD is stale; also --all runs only with --sweep and from inside a working copy

`fabric-branches` measures each branch against the clone's local
`origin/HEAD`. A clone whose `origin/HEAD` still points at an old
feature branch (here blueteam-fabric, set from a `for/` branch when it
was cloned) reports its clean, up-to-date `main` as 1410 commits "not
on origin/main", and the sweep keeps it as "work still owed".

**How to apply:** before you bring such a branch to the owner, check
`git ls-remote --symref origin HEAD` against
`git rev-parse --abbrev-ref origin/HEAD`. If they differ, run
`git remote set-head origin -a` in that clone (a local ref, harmless)
and read the report again.

Also: `fabric-branches --sweep --all` has to be run from inside a git
working copy ("not in a git working copy" otherwise), and `--all` is
accepted only together with `--sweep`. To get the report for every
copy, loop over `~/projects/*/` and run `fabric-branches` in each.

*Anchors: `tools/fabric/branches.py::refs/remotes/origin/HEAD`, `tools/fabric/branches.py::not in a git working copy`, `tools/fabric/branches.py::--sweep takes --all or --worktrees`*

*Observed 2026-12-09 (backend-dev)*
