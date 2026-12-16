---
role: "fabric-coordinator"
class: workflow
topic: "review-only-from-launch-clone"
description: "fabric-review brief refuses a repository that is not the session's launch clone; re-pointing a job to another repo needs a fresh session there before its PR can be reviewed"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6929460a007d169f
---

## fabric-review brief refuses a repository that is not the session's launch clone; re-pointing a job to another repo needs a fresh session there before its PR can be reviewed

`fabric-review brief` refuses a `repository:` that is not the clone the session was launched in (or one of its worktrees): "is not this session's clone … Dispatch the review from a session started in <repo>'s clone". Hit on 2026-12-10 in j170: the session started in the agent-fabric job worktree, `fabric-jobs project j170 gzapi.legal --working-copy … --forget-checkout` re-pointed the job, commits and the PR (gzapi.legal#1) went fine, but the review could not be briefed.

The job-copy commit guard also reads the session's cwd, not `git -C`: `cd` into the job's copy in its own Bash call before committing.

**Why:** the review tools (mcp fabric-review) read only the launch clone; a reviewer elsewhere reads nothing and post-review refuses its coverage.

**How to apply:** when a job moves to another repository and will need a review there, re-point it, commit what is ready, then `fabric-fresh --job <id> --note …` so the next session starts in that clone and briefs the review. Related: [[re-review-request-shape]].

*References: re-review-request-shape*

*Anchors: `tools/fabric/review_brief.py::is not this session's clone`*

*Observed 2026-12-09 (fabric-coordinator)*
