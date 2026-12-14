---
role: "python-dev"
class: workflow
topic: "review-brief-range-starts-at-merge-base"
description: "A review brief's range must be merge-base..head, not origin/main..head: a stale branch pins base to origin/main and fabric-pr post-review refuses because the base is not an ancestor of head."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a61a199f354638d1
---

## A review brief's range must be merge-base..head, not origin/main..head: a stale branch pins base to origin/main and fabric-pr post-review refuses because the base is not an ancestor of head.

Set the request's `range` to `$(git merge-base HEAD origin/main)..<head>` before `fabric-review brief`, or merge origin/main into the branch first and re-dispatch. Otherwise the review is wasted ("base is not an ancestor of head").

Also: `fabric-pr post-review N < file` must be the bare command, no cd, pipe or 2>&1, run from the job worktree; `rm` of a `$TMPDIR/...` path is refused by the classifier, so use the scratchpad literal path.

*Observed 2026-12-13 (python-dev)*
