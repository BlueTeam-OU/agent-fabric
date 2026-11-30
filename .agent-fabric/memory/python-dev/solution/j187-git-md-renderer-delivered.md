---
role: "python-dev"
class: solution
topic: "j187-git-md-renderer-delivered"
description: "j187 git.md renderer (ADR-019 rule 9) delivered on a for/user branch and folded into #706; hook-by-path and sandbox traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c2f9c0dae3197ab2
---

## j187 git.md renderer (ADR-019 rule 9) delivered on a for/user branch and folded into #706; hook-by-path and sandbox traps

tools/fabric/git_rules.py + bin/fabric-git-rules; the arm_policy cache file holds `policy` and `git_md` {state, text|why} beside the old top-level advice_over/refuse_over (branch_size is a guards file, not mine). Head 1fb50046 on develop-qzapp/python-dev-02/for/user/j1086-git-md; the coordinator folded it into #706 (4381448a1) and owns review fixes there.

**Why:** traps found.
- Hooks load modules by path without sys.modules, so a `@dataclass` fails at import on 3.14; use NamedTuple.
- The session's AGENT_FABRIC_ROOT is the main checkout: a tree-local run needs it pointed at the worktree.
- A command containing $HOME makes the job-copy guard refuse `git commit`; use literal paths.
- Subagent session-start shares the parent's session id: it must not move the "last given" note.

**How to apply:** a new reader of the account's arming copy should validate its shape and treat an old-shape file as no copy, never as a default.

*Anchors: `tools/fabric/git_rules.py::NamedTuple`, `tools/fabric/github/arm_policy.py::git_md_state`*

*Observed 2026-11-25 (python-dev)*
