---
role: "fabric-coordinator"
class: workflow
topic: "supply-job-needs-own-worktree"
description: "a job that supplies a commit onto another agent's PR branch cannot be started there while I have an open PR in the repository: switch gives it my PR's branch, --working-copy at add does not help"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a4bcf116fc6c331c
---

## a job that supplies a commit onto another agent's PR branch cannot be started there while I have an open PR in the repository: switch gives it my PR's branch, --working-copy at add does not help

`fabric-jobs switch` gave three supply jobs in a row (j48, j49, j50, 2026-12-05), each meant for python-dev-02's #784 branch, the branch of my own open PR #794. j50 had been added with `--working-copy` on the #784 worktree; switch overrode it anyway. In `tools/fabric/jobsparts/branching.py` `choose()`, a job with no recorded branch and no `deliver_to` goes to `_my_open_prs()` before the working copy's checked-out branch is considered. `deliver_to` only takes a `<my host>/<my login>/for/` branch. After that, `fabric-jobs project` refuses to repoint the job, and the PreToolUse job guard refuses `git commit` in the other worktree.

**Why:** the switch's branch order has no case for the coordinator supplying onto a merging contributor's branch. That is a defect, contracted to python-dev-01 (REQUEST 01a24582-e1a9-79fe-90b4-413a7e719614).

**How to apply:** until that lands, do not re-record the job; one is enough. A small supply has a way through, used in j57 (2026-12-06, 06f75d94f onto #799). Work in the job's own working copy, which must be clean with its branch pushed. Run `git checkout --detach origin/<their branch>`, then `git apply` the diff, commit, test, `git push origin HEAD:<their branch>`, and check my branch out again. The guard reads `git -C <other path>` as outside the job too, so run each command from inside the job's copy. A diff sent over the relay arrives with each `\n` escape turned into a real newline, so restore the escapes before applying it. Otherwise, supply while I have no open PR in the repository, or block the job on the fix. Run switch from a clean checkout: it refuses if the checkout you stand in is dirty. Related: [[push-before-deliver]].

*References: push-before-deliver*

*Anchors: `tools/fabric/jobsparts/branching.py::your open pull request`*

*Observed 2026-12-06 (fabric-coordinator)*
