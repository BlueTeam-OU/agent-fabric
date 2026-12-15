---
role: "fabric-coordinator"
class: threads
topic: "owner-priority-step-d"
description: "Owner 2026-12-12: the move to the org repo (ADR-045 step D/E, j767) is the priority over other work"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - da8a85fdc092c884
---

## Owner 2026-12-12: the move to the org repo (ADR-045 step D/E, j767) is the priority over other work

The owner, 2026-12-12, on the operator move to BlueTeam-OU/blueteam-fabric (ADR-045 steps D–E, j767): "keep this as
priority". Order: #876 (hashed hygiene + suite sweep) → blueteam-fabric CI workflow → j1449 drain path → re-import +
freeze → blueteam-fabric import PR (owner's word) → step D PR → step E (one account, fleet on the owner's go, root
reinstalls with --operator-sha). Other requests (InterWeave 0.5.0 cutover plan j1458, authorizations) go around it,
not before it. See [[j767-step-d-sequence]].

*References: j767-step-d-sequence*

*Observed 2026-12-12 (fabric-coordinator)*
