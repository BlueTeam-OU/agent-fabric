---
role: "python-dev"
class: solution
topic: "a-hook-path-for-clones-outside-the-wired-set-must-be-written-by-every-path-that-makes-worktrees-from"
description: "Every path that makes worktrees from a clone outside the bootstrap-wired set must pass through the one function that sets the hooks path, or no commit trailer is stamped and CI fails"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 30fa37a8362d2384
---

## Every path that makes worktrees from a clone outside the bootstrap-wired set must pass through the one function that sets the hooks path, or no commit trailer is stamped and CI fails

switch writes core.hooksPath into registered clones outside projects/ before any worktree is made: it skips an unregistered checkout, the engine's own repository (same git common dir) and a value already set; the value is the real path of the main checkout's githooks. Never anchor on a job worktree of the engine. It says the written value and says it also when the switch is then refused.

**Why:** a drain clone outside the wired set had no hooks path, so no role trailer was stamped and CI refused its commit.
**How to apply:** a local-path origin does not match the registry, so test clones are registered by marker plus info/exclude; an 'engine skipped' positive control is meaningless, use the engine-unset case; say which load-red suites pass alone in the PR body before arming.

*Observed 2026-12-13 (python-dev)*
