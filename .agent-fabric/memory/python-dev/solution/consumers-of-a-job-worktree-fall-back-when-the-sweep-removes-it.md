---
role: "python-dev"
class: solution
topic: "consumers-of-a-job-worktree-fall-back-when-the-sweep-removes-it"
description: "When job records carry a worktree path, every consumer needs a fallback to the project working copy because the leave sweep removes a delivered job's worktree; fixtures must clear worktree and never run the real launcher with an empty root."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 516ee19c405626a1
---

## When job records carry a worktree path, every consumer needs a fallback to the project working copy because the leave sweep removes a delivered job's worktree; fixtures must clear worktree and never run the real launcher with an empty root.

- A fresh job starts in its own worktree and `transition()` sets `working_copy` together with `worktree`. The leave sweep then removes a delivered job's worktree, so anything that runs git for a job (all of settle) must go through `settle.checkout_of(job)`, which falls back to `records.working_copy_of(project)` when the path is gone. A stale working_copy once made a relaunch chdir into old code.
- clean_targets ignores a working_copy equal to the worktree; after_leaving and `_worktree_path` use `vcs.main_checkout`. `project --working-copy <own worktree>` only syncs working_copy.
- A test that calls a helper directly does not cover its call sites; test through the caller (e.g. `settle._branch_tips`).
- A fixture setting a job's `worktree` for one case must clear it for later cases (worktree beats working_copy in launch.py).
- A test must not run the real launcher with an empty AGENT_FABRIC_ROOT (CODE_ROOT is then the live tree and fetches origin): copy tools/fabric into the fixture fabric and run that copy.

*Anchors: `tools/fabric/jobsparts/settle.py::checkout_of`, `tools/fabric/jobsparts/vcs.py::main_checkout`*

*Observed 2026-12-13 (python-dev)*
