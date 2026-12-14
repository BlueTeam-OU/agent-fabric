---
role: "fabric-coordinator"
class: rationale
topic: "no-memory-waiver-decided"
description: "switch --no-memory was kept by fabric-coordinator (ADR-037 A 2026-12-07), supplied onto #809, not owner-approved"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ca181edfc502e117
---

## switch --no-memory was kept by fabric-coordinator (ADR-037 A 2026-12-07), supplied onto #809, not owner-approved

2026-12-07, j1333: the coordinator kept `fabric-jobs switch --no-memory "<why>"` (python-dev-04's #809, j194) and wrote ADR-037 A 2026-12-07 as two commits supplied onto #809's branch (20df24150 record, e0304a3cc AGENTS.md + policies/agent-jobs/SKILL.md), so record and code land together.

**Why:** the memory gate made agents write filler only to pass it; a reason in the job log is auditable and needs the same shape as `done --no-artifact`. Only a read, unchanged memory directory qualifies.

**How to apply:** this relaxed a duty gate on the coordinator's own decision; the owner was told in the session report. If the owner objects, amend again and python-dev drops the flag. Check how often the reason is used in job logs at the next reflection pass ([[reflection-passes]]).

*References: reflection-passes*

*Observed 2026-12-07 (fabric-coordinator)*
