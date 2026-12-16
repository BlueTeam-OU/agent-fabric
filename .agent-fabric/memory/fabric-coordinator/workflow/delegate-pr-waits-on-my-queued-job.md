---
role: "fabric-coordinator"
class: workflow
topic: "delegate-pr-waits-on-my-queued-job"
description: "Before blocking a job on a delegate's PR, read the PR's last REQUESTs to me: it may itself wait on a job of mine still queued, a silent deadlock"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a74c68faca378e6c
---

## Before blocking a job on a delegate's PR, read the PR's last REQUESTs to me: it may itself wait on a job of mine still queued, a silent deadlock

2026-12-07, j1274 (fresh session attributed to the wrong job): the fix was delegated to
python-dev-04 and sits on agent-fabric#809 (05ec459dc, `fabric-fresh --job` refuses while another
job is active). j1274 and j1204 were blocked on pr:#809, and #809 had stood open since 13:22Z,
green, because it waited on me: the ADR-037 rule 10 step 1 amendment for `switch --no-memory`
that I had promised on their branch (REPLY 01a24e09), queued twice as j1311 and j1333 and never
started. Nothing on the board showed it: the blocker read "waiting (open)".

**How to apply:** when a job blocks on another agent's PR, `fabric-history <pr number>` for
REQUESTs to me on it and `fabric-jobs list | grep <pr>`; a queued job of mine on that PR goes
first, and the blocked one names it. Related: [[delegated-job-cleared-may-be-done]],
[[dup-jobs-from-one-request]].

*References: delegated-job-cleared-may-be-done, dup-jobs-from-one-request*

*Anchors: `tools/fabric/fresh.py::--job`*

*Observed 2026-12-07 (fabric-coordinator)*
