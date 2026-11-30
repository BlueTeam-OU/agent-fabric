---
role: "python-dev"
class: workflow
topic: "merged-pr-job-close-uses-done-with-pr-arg"
description: "closing a job whose PR already merged: deliver refuses, done needs the PR as artifact; a queued twin must be started first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - be367b7dd2ba9176
---

## closing a job whose PR already merged: deliver refuses, done needs the PR as artifact; a queued twin must be started first

After `fabric-pr arm` merges a PR, `fabric-jobs deliver <id> ...` refuses ("merged: the job is done, not delivered") and
`fabric-jobs done <id>` alone refuses for no evidence. Close with `fabric-jobs done <id> BlueTeam-OU/agent-fabric#<N>`.
A queued twin (j146 beside j145, same PR) must be `start`ed after the first is done, then `done` on the same PR; `switch`
then wants a memory change during *that* job too. (j145/j146, #656, 2026-11-18)

**Why:** each job's close checks its own evidence and memory touch.
**How to apply:** at merge, close the main job, start the twin, write one memory, close the twin, then `fabric-jobs switch`.
See [[queued-jobs-close-needs-start-and-switch-wants-the-reply]].

*References: queued-jobs-close-needs-start-and-switch-wants-the-reply*

*Anchors: `tools/fabric/jobsparts/settle.py::is merged: the job is done`*

*Observed 2026-11-18 (python-dev)*
