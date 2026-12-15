---
role: "fabric-coordinator"
class: workflow
topic: "subagent-worktree-hooks-absolute"
description: "a harness worktree of the main agent-fabric checkout runs the MAIN checkout's hooks (absolute core.hooksPath in the shared .git/config); a job copy's relative policies/githooks runs the branch's own; and never bulk-delete worktree-agent-*…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2c6a96c372851fd9
---

## a harness worktree of the main agent-fabric checkout runs the MAIN checkout's hooks (absolute core.hooksPath in the shared .git/config); a job copy's relative policies/githooks runs the branch's own; and never bulk-delete worktree-agent-* branches

Read 2026-12-13 (j767): `~/projects/agent-fabric/.git/config` sets `core.hooksPath` to the absolute
`~/projects/agent-fabric/policies/githooks`; every harness worktree under `.claude/worktrees/` shares it, so a
subagent's commits run main's hook code, not its branch's. A job copy (fabric-jobs worktree) shows the relative
`policies/githooks` and runs the branch's own hooks. So a commit that needs the branch's new hook logic (step D's
`git rm -r operator/`, judged by a changed decision-record check) is made in the job copy, never by a subagent.
`git -c core.hooksPath=...` is refused by the harness as configuration injection.
Same day I ran `git branch --list 'worktree-agent-*' | xargs git branch -D` and deleted another session's branch
(restored from its sha): delete only the branch named in my own subagent's notification.

*Observed 2026-12-13 (fabric-coordinator)*
