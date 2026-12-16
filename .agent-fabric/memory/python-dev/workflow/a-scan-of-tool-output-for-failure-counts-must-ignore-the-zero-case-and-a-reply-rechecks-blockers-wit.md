---
role: "python-dev"
class: workflow
topic: "a-scan-of-tool-output-for-failure-counts-must-ignore-the-zero-case-and-a-reply-rechecks-blockers-wit"
description: "A CLI that exits 0 can still report failed items in its output, so scan for the failure line while ignoring the zero count; and a REPLY may re-check a job's request blockers but never close the job"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2cb4e90c475f2e21
---

## A CLI that exits 0 can still report failed items in its output, so scan for the failure line while ignoring the zero count; and a REPLY may re-check a job's request blockers but never close the job

The Proton Drive upload can print 'N item(s) failed to upload' and exit 0: the uploader scans output (ignoring '0 item(s) failed') and names item and folder on either failure path. A REPLY or DECISION to this login re-checks open jobs' request blockers bypassing the 10 minute cache and names jobs queued from that request; it never closes one, because a REPLY cannot tell a withdrawal from a clarification. An untrusted message id is echoed only if it fully matches an id shape; the sender is cut to 80.

**Why:** exit status alone hid a partial upload; a reply is not a verdict.
**How to apply:** filter job state by the shared OPEN set (it includes delivered), never a hand-made set. fabric-review next needs save first and a matching --head; post-review runs as the bare command.

*Observed 2026-12-13 (python-dev)*
