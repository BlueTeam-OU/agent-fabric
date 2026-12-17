---
role: "fabric-coordinator"
class: workflow
topic: "drain-recut-needs-history-without-prior-cut"
description: "Re-cutting a drain half on a branch that already commits the previous cut writes almost nothing: the assembler refuses every section an earlier commit held; re-run on a detached worktree at origin/main"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f2d4f263579e2d99
---

## Re-cutting a drain half on a branch that already commits the previous cut writes almost nothing: the assembler refuses every section an earlier commit held; re-run on a detached worktree at origin/main

j259 pass 9 (2026-12-16): j259's branch carried the previous cut acd680921; restoring
.agent-fabric/memory to origin/main in its worktree and re-running the bundles gave python-dev
`slices= 1` where pass 5 gave 67. Each refusal read "is a text of this section an earlier commit of
its slice held, not the text it holds now (the section is gone); not written". shapes.py runs
`git log` on HEAD (not --all), so the committed prior cut looks like a deliberate later edit.

A detached worktree at origin/main (`git worktree add --detach ~/drain-wc/<stamp>/af-recut origin/main`)
gave `slices= 67` on a one-bundle probe; the full pass ran there and its tree was copied onto the branch.

**Why:** restoring files does not restore history; the undo guard reads history.
**How to apply:** a re-cut always runs on a tree whose HEAD history lacks the previous cut; probe one
bundle's `slices=` count against the earlier pass before the full run. Save any clone file the run
rewrites (e.g. another half's last-drain-report.json) aside first: the snapshot keeps only hashes.
Related: [[drain-reset-to-pr-base-not-head]], [[drain-after-step-d-procedure]].

*References: drain-after-step-d-procedure, drain-reset-to-pr-base-not-head*

*Anchors: `tools/fabric/assembler/shapes.py::--diff-filter=AMR`*

*Observed 2026-12-16 (fabric-coordinator)*
