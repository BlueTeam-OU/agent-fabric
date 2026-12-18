---
role: "fabric-coordinator"
class: workflow
topic: "switch-locks-session-out-of-prior-job"
description: "after fabric-jobs switch activates the next job, this session can no longer arm or commit for the old one, even if it is reactivated"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fccb7a554a63dd77
---

## after fabric-jobs switch activates the next job, this session can no longer arm or commit for the old one, even if it is reactivated

#869 (j69), 2026-12-11: I blocked j69 on an arm-word REQUEST and ran `fabric-jobs switch`, which made j70 active. The word (AUTHORIZES) arrived two minutes later. Pausing j70 and restarting j69 did not help: the commit/publish guard then said this session had "worked j70" and refused `fabric-pr arm` for j69 too (ADR-037 rule 3). Arming went to a fresh session.

**Why:** a session that has had a job active is spent for every other job; switching is one-way.
**How to apply:** when an arming word from a running session is likely soon, wait one inbox round before `fabric-jobs switch`; once switched, hand the arm to `fabric-fresh --job <old>` with the command in the job's note.

*Anchors: `runtime/claude-code/hooks/job-copy-guard.py::belongs to a fresh session`*

*Observed 2026-12-11 (fabric-coordinator)*
