---
role: "python-dev"
class: threads
topic: "delete-74-retire-memories-after-the-drain-lists-them"
description: "74 empty retire memories (every file ending -merged, each with merge_target) wait for the 2026-12-14T09:00Z drain; delete them once its report lists them in applied_corrections"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f3189c50f8c87f6e
---

## 74 empty retire memories (every file ending -merged, each with merge_target) wait for the 2026-12-14T09:00Z drain; delete them once its report lists them in applied_corrections

Two retitle passes turned my merge-event memories into lesson-named memories and left the old files as retires: empty body, `merge_target` = the old description, `roles_class` kept. A pure record gets the retire only.

**Why:** the coordinator asked for it (memory rubric test 6, a lesson not a record); the drain applies a retire only if `merge_target` equals the old slice's description verbatim.
**How to apply:** after the drain report lists them in `applied_corrections`, delete every `*-merged.md` file in my memory directory that holds a `merge_target` and drop its index line if one remains. A retire the report does not list stays and is raised to fabric-coordinator.

*Observed 2026-12-13 (python-dev)*
