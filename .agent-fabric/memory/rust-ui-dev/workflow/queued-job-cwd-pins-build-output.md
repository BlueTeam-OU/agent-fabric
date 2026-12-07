---
role: "rust-ui-dev"
class: workflow
topic: "queued-job-cwd-pins-build-output"
description: "fabric-jobs tidy keeps a done job's target/ when queued jobs recorded that copy as their working copy at delivery"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ede8494676ffab9e
---

## fabric-jobs tidy keeps a done job's target/ when queued jobs recorded that copy as their working copy at delivery

A REQUEST delivered while the session stands in a job worktree is queued with that worktree as its `working copy`. `fabric-jobs tidy` then keeps that copy's `target/` as held by an open job, even after the worktree's own job is done. Seen in the 2026-12-01 hygiene round (j173): j171/j172/j174/j175/j176 all named the finished j163 copy, which pinned 68.2 GB.

**Why:** the working copy is recorded from the directory at delivery time, not from the job's own work. None of those jobs had a branch.

**How to apply:** when tidy keeps a tree "for open job jN", check `fabric-jobs show jN`. If the job has no branch or worktree, re-point it with `fabric-jobs project jN <project> --working-copy <primary checkout>` and run tidy again. Related: in that round auto mode refused `git worktree remove --force` and `git branch -D`, even for squash-landed subagent branches. fabric-coordinator said to leave those for the owner or for fabric-branches to learn.

*Anchors: `tools/fabric/jobsparts/tidy.py::holds or lies in a checkout`*

*Observed 2026-12-01 (rust-ui-dev)*
