---
role: "python-dev"
class: workflow
topic: "post-crash-checks-recipe"
description: "after a host crash: fsck per object store, commit-graph fix, stale gpg lock, worktree removal without force (j181-j183, 2026-11-23)"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 73bbd3fbd16103a8
---

## after a host crash: fsck per object store, commit-graph fix, stale gpg lock, worktree removal without force (j181-j183, 2026-11-23)

Order that worked after the 2026-11-23 crash: fsck each object store once (worktrees share one; `git rev-parse --git-common-dir`), then status, locks, interrupted-op files, `worktree prune -n`, branch tracking after `fetch --prune`; only then cleanup.

- "for commit-graph" only: `git -c core.commitGraph=false fsck --no-dangling` clean means `git commit-graph write --reachable` fixes it.
- `fabric-branches --sweep` keeps worktrees with ignored build paths; a merged job's worktree goes with plain `git worktree remove` (no --force), then a second sweep deletes the branch. `[gone]` upstream = merged and deleted on origin.
- `fabric-jobs switch` also wants a REPLY to every REPLY-EXPECTED request the jobs came from: a reply names one `IN-REPLY-TO`, so a request answered inside another's reply still needs its own short REPLY. Queued jobs must be `start`ed one at a time before `done`.
- Stale gpg lock: see [[j180-ctl-state-completion-merged]].

**Why:** the sweep and switch refusals are not obvious. **How to apply:** run the consistency checks before removing anything.

*References: j180-ctl-state-completion-merged*

*Anchors: `tools/fabric/branches.py::sweep`*

*Observed 2026-11-23 (python-dev)*
