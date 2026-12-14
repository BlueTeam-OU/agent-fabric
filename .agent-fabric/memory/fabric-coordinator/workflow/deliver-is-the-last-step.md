---
role: "fabric-coordinator"
class: workflow
topic: "deliver-is-the-last-step"
description: "fabric-jobs deliver leaves no active job, and the job-copy guard then refuses every git commit/push in the session — deliver only after the last commit is pushed"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60350b3a507dbba3
---

## fabric-jobs deliver leaves no active job, and the job-copy guard then refuses every git commit/push in the session — deliver only after the last commit is pushed

After `fabric-jobs deliver j162 …` (2026-12-09) a follow-up wording commit was refused by
the job-copy guard: "This session worked job j162, which has left active, and no job is
active". `fabric-jobs start j162` reactivated it; commit, push, deliver again.

**Why:** ADR-037 rule 3 — once a worked job leaves active, the next work is a fresh session.
**How to apply:** finish every commit (advisor/self-check fixes included) and push before
`deliver`; if caught, `fabric-jobs start <job>` and re-deliver. See [[push-before-deliver]].

*References: push-before-deliver*

*Anchors: `runtime/claude-code/hooks/job-copy-guard.sh::job-copy`*

*Observed 2026-12-09 (fabric-coordinator)*
