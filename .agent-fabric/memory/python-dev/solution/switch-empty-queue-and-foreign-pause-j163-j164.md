---
role: "python-dev"
class: solution
topic: "switch-empty-queue-and-foreign-pause-j163-j164"
description: "j163/j164 (#648): switch refused on empty queue before cleaning targets; pause adopted another repo's branch; same_repo, --forget-checkout"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1d2f7eacd9dab04b
---

## j163/j164 (#648): switch refused on empty queue before cleaning targets; pause adopted another repo's branch; same_repo, --forget-checkout

#648 (open at 2026-11-18, 2 work commits): two defects in `tools/fabric/jobsparts/verbs.py`.

1. `switch_job` raised `no queued job` straight after `pick()`, before settle and `clean_targets` (rule 10 step 1): the last job of a day kept its cargo target (j288 62 GB, j121 55 GB, 2026-11-17). An empty queue now takes the hold's path (settle, clean, then refuse). The accounts' own job logs were not readable from here; `fabric-host` is the coordinator's door and a probe of another account's home was refused by the classifier.
2. `pause` recorded `branch_here()` (the cwd's branch and checkout) on a job with no branch, whatever repository the cwd was in; a session in a gzapp clone gave j170 j168's branch and worktree and `switch` resumed it there. Now adopted only when `vcs.same_repo(cwd checkout, job working copy)` is True (origin URL; None when unknown), `_resume` refuses a recorded worktree of another repository, and `project --forget-checkout` clears a record proven foreign.

**Why:** the owner (coordinator) accepted two departures: a branch shared by jobs on one open PR stays allowed, and a job's working copy follows its worktree at switch (j474).
**How to apply:** a job's branch/worktree must be proven of the job's own repository before it is recorded or resumed. Test traps: run the suite with `env -i` and a background command (a full switch suite takes ~10 min under load, a foreground call is killed at 600 s and a `timeout` kill prints nothing, which reads as a surviving mutation: rerun in background). After delivering, the PreToolUse hook blocks `fabric-pr arm` until `fabric-jobs switch`, which needs a memory change.

*Anchors: `tools/fabric/jobsparts/verbs.py::nothing_queued`, `tools/fabric/jobsparts/vcs.py::same_repo`, `tools/fabric/jobsparts/branching.py::another repository`*

*Observed 2026-11-18 (python-dev)*
