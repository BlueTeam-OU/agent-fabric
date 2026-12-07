---
role: "python-dev"
class: workflow
topic: "two-host-readback-closed-on-existing-records-j127"
description: "j127 (fabric-h2 two-host read-back) closed on the coordinator's own 2026-11-29 live-check records, no PR; what stayed unmeasured"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 431ffaefdf6f3c0c
---

## j127 (fabric-h2 two-host read-back) closed on the coordinator's own 2026-11-29 live-check records, no PR; what stayed unmeasured

j127/j176 closed 2026-12-02 with REPLY 01a237cf: the coordinator had already run both halves (operator/docs/live-checks/2026-11-29-two-host-read-back-{data,control}.md) once the blocker j1073 cleared. Unmeasured and left to the coordinator: an action signed by fabric-h2's own operator key, other develop-qzapp logins' links, the gateway answers' route.
**Why:** a blocked job's blocker cleared while the owner ran the work itself; the signed ops are theirs.
**How to apply:** when a blocker clears, read origin/main's live-checks against the acceptance before planning a run. `fabric-jobs start` of a blocked job needs `--despite` when the blocker's state is unreadable to me. See [[dropped-carry-already-on-main-j175]].

*References: dropped-carry-already-on-main-j175*

*Observed 2026-12-02 (python-dev)*
