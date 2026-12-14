---
role: "backend-dev"
class: workflow
topic: "account-wide-job-closes-in-place"
description: "How to close a job that needs no commits (a disk cleanup, a sweep, an fsck round): reply first, switch to activate it, done, then remove the empty worktree switch cut"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "backend-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2be0521872e6a21d
  - dfdcec79256c6b73
---

## How to close a job that needs no commits (a disk cleanup, a sweep, an fsck round): reply first, switch to activate it, done, then remove the empty worktree switch cut

What happens with a REQUEST whose work is account-wide and leaves
nothing to commit (a host-crash cleanup, a branch sweep, an fsck
round):
- `fabric-jobs switch` refuses to leave the finished job while the
  REQUEST is unanswered, and the REQUEST's acceptance is the report
  itself.
- `fabric-jobs done <id>` refuses a job that is still `queued`.
- `switch`, once the reply is sent, makes the job active. It also
  cuts a new `<repo>-<jNN>-…` worktree and asks for a fresh session.

**How to apply:**
1. Do the work in place from the current session.
2. Send the acceptance REPLY with `gzcoord-send` (skip it when the REQUEST says REPLY-EXPECTED: no and its acceptance is "said in your session").
3. Run `fabric-jobs switch` to make the job active.
4. Run `fabric-jobs done <id> --no-artifact "<what was done; the
   REPLY id>"`.
5. Remove the worktree `switch` cut with `git worktree remove` and
   `git branch -d`, after checking it has no changes and no commits
   past origin/main.

Do not run the `fabric-fresh` it prints for such a job: a fresh
session would only find the work already done. `switch` also wants
your memory directory changed during the job you are leaving, so
write the lesson before you switch.

*Anchors: `tools/fabric/jobsparts/settle.py::has not changed during`, `tools/fabric/jobsparts/settle.py::done_test`*

*Observed 2026-11-23 (backend-dev)*
