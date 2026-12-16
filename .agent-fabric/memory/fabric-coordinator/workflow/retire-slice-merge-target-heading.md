---
role: "fabric-coordinator"
class: workflow
topic: "retire-slice-merge-target-heading"
description: "to retire a drained threads slice, set merge_target to the slice's heading, which is the source memory's description, with an empty body"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4da1da53c8bd30fe
---

## to retire a drained threads slice, set merge_target to the slice's heading, which is the source memory's description, with an empty body

A drained slice's section heading is `## <the source memory's description>`
(seen on .agent-fabric/memory/fabric-coordinator/threads/*.md). To retire a
closed thread, overwrite the source memory in place: same name, empty body,
`merge_target: "<its description>"`. The memory check warns "names no
section" while the slice is only in an unlanded drain; that is expected.
Done 2026-12-14 for j767-step-d-sequence (j1502, REQUEST 01a27622 from
operator-fabric-h2's j259 drain).

*Anchors: `.agent-fabric/memory/fabric-coordinator/threads/adr-043-managed-settings-option-1.md::## owner 2026-10-31`*

*Observed 2026-12-15 (fabric-coordinator)*
