---
role: "fabric-coordinator"
class: workflow
topic: "delegated-job-cleared-may-be-done"
description: "A job \"delegated to <agent>\" whose blocker cleared may already be done by the delegate's PR; read main before working it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7b8148b7e8ce8086
---

## A job "delegated to <agent>" whose blocker cleared may already be done by the delegate's PR; read main before working it

j1041 (stale "one API read" comment in runtime/control/agent-fabric-scheduled-red.service) was
blocked "delegated to python-dev-02" on their j212; when j212 closed, the fix had already landed in
agent-fabric#810 (f6c7bb1d1, c56e00d74). Its recorded working copy no longer existed, so
`fabric-jobs switch` refused; re-pointed with `fabric-jobs project j1041 agent-fabric
--working-copy ~/projects/agent-fabric`, then start + done naming the PR (done refuses a blocked job).
How to apply: on a cleared delegation blocker, grep origin/main for the subject first; close with
the delegate's PR as the artifact. Same day j1101 (d062b84ce) and j1148 (a23ca63fe) were closed against #810 the same way: one delegate PR can clear several queued jobs. Related: [[drain-job-title-claims-go-stale]].

*References: drain-job-title-claims-go-stale*

*Observed 2026-12-07 (fabric-coordinator)*
