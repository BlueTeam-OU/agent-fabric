---
role: "devex-tooling"
class: workflow
topic: "fabric-jobs-paused-resumes-before-queued"
description: "fabric-jobs switch resumes a paused job ahead of a queued one; a job waiting on others is blocked with a checkable --on, or switch re-picks it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a4c3f8700c3402c4
---

## fabric-jobs switch resumes a paused job ahead of a queued one; a job waiting on others is blocked with a checkable --on, or switch re-picks it

`fabric-jobs switch` resumes a paused job before it starts a queued one. If you pause a job that is only waiting on other agents or on time (j142 on 2026-10-18), switch hands it straight back. Use `fabric-jobs block <id> --on request:<message-id>` (or `pr:<owner/repo>#<n>`, `job:<login>/j<n>`, or free text starting `owner: …`) instead. Plain free text is refused as "not a checkable blocker". Switch also requires the memory directory to have changed since the job last became active, and a resume counts as becoming active.

**Why:** pausing j142 made switch pick it again over the actionable j143, and two refusals followed.

**How to apply:** when a job ends waiting on someone else, block it on the message id you are waiting for, put the remaining state in memory first, then switch.

*Observed 2026-10-18 (devex-tooling)*
