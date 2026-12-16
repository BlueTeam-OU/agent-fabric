---
role: "devex-tooling"
class: workflow
topic: "worktree-dispatch-follows-shell-cwd"
description: "A worktree-isolated subagent is cut from the repository the session's shell last cd'd into, not the job copy"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6405baed3fc395f7
---

## A worktree-isolated subagent is cut from the repository the session's shell last cd'd into, not the job copy

A `cd` into another repository in a Bash call (e.g. reading a settings repo's consumer
code) moves the session's primary working directory, and the next `isolation: "worktree"`
dispatch is cut from THAT repository. On j418 (2026-12-11) a code-medium agent got a worktree of
agent-fabric-settings instead of agent-fabric and returned with nothing done.

**Why:** the harness carries a successful `cd` to the next call and bases worktrees on it.
**How to apply:** read other repositories with `git -C` or absolute paths, or `cd` back to the
job copy before dispatching; check the "Primary working directory" line before an Agent call.

*Observed 2026-12-11 (devex-tooling)*
