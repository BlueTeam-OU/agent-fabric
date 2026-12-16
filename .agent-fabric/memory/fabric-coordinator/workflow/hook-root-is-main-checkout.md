---
role: "fabric-coordinator"
class: workflow
topic: "hook-root-is-main-checkout"
description: "A worktree's git hooks run the MAIN checkout's guard code (core.hooksPath → ~/projects/agent-fabric/policies/githooks), so a branch that moves what the guards read is judged by the old code until it merges"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9bf8d16891e01ed0
---

## A worktree's git hooks run the MAIN checkout's guard code (core.hooksPath → ~/projects/agent-fabric/policies/githooks), so a branch that moves what the guards read is judged by the old code until it merges

core.hooksPath on every account points to `~/projects/agent-fabric/policies/githooks`. The forwarder
computes its root from its own path, so `commit_hooks.py pre-commit` runs main's code against the
worktree's staged tree.

Seen 2026-12-13 on #890 (j767, step D). Staging `docs/adr/README.md` was refused with "adr check:
57 finding(s)": every `**Evidence:** docs/live-checks/... does not exist`. Main's adr check
(a1bef082) looks for live checks in the engine tree, and step D removed them from it. The
branch's own guard (`fabric-python tools/fabric/guards/commit_hooks.py pre-commit $PWD`) exited 0.

**Why:** the refusal is the old guard judging the new layout, not a defect of the branch.
**How to apply:** first run the branch's own guard on the staged tree. If it passes, commit with
`git -c core.hooksPath=$PWD/policies/githooks commit ...`: the branch's hooks, no hook skipped,
trailers still stamped (10898941 on #890). Never `--no-verify`. A worktree with no
`blueteam-fabric` beside it also fails clone-reading checks (a subagent worktree under
`.claude/worktrees/`). Related: [[tests-and-suite]].

*References: tests-and-suite*

*Anchors: `policies/githooks/pre-commit::commit_hooks.py`*

*Observed 2026-12-13 (fabric-coordinator)*
