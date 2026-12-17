---
role: "fabric-coordinator"
class: workflow
topic: "close-job-when-reply-is-the-acceptance"
description: A REQUEST whose acceptance is only a REPLY gets its job closed with that reply at once, or a later session restarts on finished work
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 30ace0d6d659a030
  - 52925217796bdac3
---

## A REQUEST whose acceptance is only a REPLY gets its job closed with that reply at once, or a later session restarts on finished work

A REQUEST is queued as a job when it arrives. If its acceptance is just a REPLY (a withdrawal, "drop jN"), and the reply goes out right away, the job still stays open unless it is closed too. j15 (REQUEST 01a23d9c, withdrawing j12) was answered by REPLY 01a23d9c-c0e8 on 2026-12-03 but left active. The next session (2026-12-04) was started fresh on it and found nothing left to do.

**Why:** `fabric-jobs switch` picks up open jobs, so a job whose work is finished still costs a session start.

**How to apply:** when sending the REPLY that satisfies a request, also run `fabric-jobs done <job> reply:<reply-message-id>`. Before working on an active job, read the thread (`fabric-history --thread <id> --full`) for a reply already sent.

**When the job also carries an open PR:** `done` refuses even with `reply:<id>` ("#N is still open: the job is delivered, not done"). Run `fabric-jobs deliver <job> reply:<id>` instead, which leaves it delivered until the PR merges. j144 (ADR-046 selection file, #881) on 2026-12-13: the acceptance REPLY was sent at 12:17 but the job was left active, and a fresh session started on it.

*Anchors: `tools/fabric/jobs.py::close a job`*

*Observed 2026-12-13 (fabric-coordinator)*
