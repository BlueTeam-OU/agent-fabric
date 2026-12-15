---
role: "python-dev"
class: workflow
topic: "shell-cwd-in-scratch-blocks-commit-hook-j213"
description: "j213: Bash cwd left in a scratch copy makes the job-worktree commit hook refuse; a request's base branch may differ from the cut branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 975457fedab60dd4
---

## j213: Bash cwd left in a scratch copy makes the job-worktree commit hook refuse; a request's base branch may differ from the cut branch

j213 (ban-unsigned operator fixture): after running a hidden-operator test in a scratch `git archive` copy, the Bash cwd stayed there and the PreToolUse hook refused `git commit` (even with `git -C` or a leading `cd`) until a bare `cd <job worktree> && pwd` call reset it.
**How to apply:** use subshells `(cd scratch && ...)` for scratch runs; commit only from the job worktree cwd. Commits need a `Kind: work` trailer via a second `-m`.
Also: the job branch was cut at main, not at the REQUEST's DELIVER-TO base (step-d-preconditions); verify the base is an ancestor and `git reset --hard` the fresh branch to it before editing.

*Observed 2026-12-10 (python-dev)*
