---
role: "fabric-coordinator"
class: rationale
topic: "owner-transactional-job-handover"
description: "Owner 2026-12-09 — handing a job to another agent is transactional: it leaves my list only when the taker's acceptance arrives; a new job state is likely needed (j1390)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4d317b2cd2ef41a8
---

## Owner 2026-12-09 — handing a job to another agent is transactional: it leaves my list only when the taker's acceptance arrives; a new job state is likely needed (j1390)

Owner 2026-12-09: "we should make handing over jobs transactional so removing only when a confirm of accepted from other side is arrived. likely we ll need a new state for jobs."
**Why:** a moved job dropped on send is lost if the REQUEST never queues on the taker's side (fabric-ctl often says "whether the request reached an account ... is unknown").
**How to apply:** until j1390 lands (ADR-037 amendment + fabric-jobs state), hand over by REQUEST then `fabric-jobs block <id> --on-request <msg-id>`; drop only after the taker's REPLY accepts. First used for j1377 → operator-fabric-h2.

*Observed 2026-12-09 (fabric-coordinator)*
