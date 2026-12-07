---
role: "fabric-coordinator"
class: workflow
topic: "close-job-when-reply-is-the-acceptance"
description: A REQUEST whose acceptance is only a REPLY gets its job closed with that reply at once, or a later session restarts on finished work
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 52925217796bdac3
---

## A REQUEST whose acceptance is only a REPLY gets its job closed with that reply at once, or a later session restarts on finished work

A REQUEST is queued as a job when it arrives. If its acceptance is just a REPLY (a withdrawal, "drop jN"), and the reply goes out right away, the job still stays open unless it is closed too. j15 (REQUEST 01a23d9c, withdrawing j12) was answered by REPLY 01a23d9c-c0e8 on 2026-12-03 but left active. The next session (2026-12-04) was started fresh on it and found nothing left to do.

**Why:** `fabric-jobs switch` picks up open jobs, so a job whose work is finished still costs a session start.

**How to apply:** when sending the REPLY that satisfies a request, also run `fabric-jobs done <job> reply:<reply-message-id>`. Before working on an active job, read the thread (`fabric-history --thread <id> --full`) for a reply already sent.

*Anchors: `tools/fabric/jobs.py::close a job`*

*Observed 2026-12-04 (fabric-coordinator)*
