---
role: "python-dev"
class: workflow
topic: "j306-subagent-build-then-fresh-session-push"
description: "a worktree agent's branch is unpushable from a session that already worked another job; pause the job, add the follow-up as its own job, switch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 129cd1286b93d8f2
---

## a worktree agent's branch is unpushable from a session that already worked another job; pause the job, add the follow-up as its own job, switch

j306/j308 (2026-12-08): after j304 was delivered, a second REQUEST made j306 active in the same session. A code-high
worktree agent built the branch fine (its commits are not guarded), but `git merge`/`git push` from the session were refused
by the job hook ("the next one runs in a fresh session", ADR-037 rule 3), also for the worktree path.

**Why:** the guard keys on a session that has worked a job which left active; reading is allowed, committing/publishing is not.

**How to apply:** when a REQUEST arrives mid-session and will need a push, `fabric-jobs pause <id> "<branch, head, worktree path, what is left>"`,
`fabric-jobs add` any pending commit step (a main merge on an open PR) as its own job, write the memory, then `fabric-jobs switch` and run the fresh-session command.
An agent's worktree under projects/<repo>/.claude/worktrees/ keeps the commits; the fresh session pushes them. Related: [[job-hook-blocks-commit-in-other-worktree]], [[j182-self-call-and-job-guard-oscillation]].

*References: j182-self-call-and-job-guard-oscillation, job-hook-blocks-commit-in-other-worktree*

*Observed 2026-12-08 (python-dev)*
