---
role: "fabric-coordinator"
class: solution
topic: "taxonomy-id-rename-alias"
description: "after a project id rename, a taxonomy's \"project\" may be the new id or a renamed_from alias; old records resolve through renamed_from, not projects.include"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric-fleetdeck"
    working_copy: herdr
derived_from:
  - a7fa815e34386737
---

## after a project id rename, a taxonomy's "project" may be the new id or a renamed_from alias; old records resolve through renamed_from, not projects.include

The deck's project id moved from herdr to agent-fabric-fleetdeck (agent-fabric#779, deck #67 merged 2026-12-05). lint.py's identity check accepts a taxonomy whose `project` equals the registry id or one of its `renamed_from` aliases. Old-id job rows and memory origins resolve through `renamed_from` (workingcopy.canonical_project, layout.current_project). The PR #67 review found no reader of `projects.include` in tools/. Keeping `herdr` there is harmless, but it is not what makes old records attribute.

**Why:** if `herdr` is ever removed from `include`, the reason to keep it is not proven, so it is not a blocker.
**How to apply:** for the next project rename, the registry's `renamed_from` carries old-id attribution. Updating `include` is cosmetic until someone finds a reader of it.

*Anchors: `agent-fabric:tools/fabric/lint.py::renamed_from`, `agent-fabric:operator/projects/registry.json::"renamed_from": ["herdr"]`, `agent-fabric-fleetdeck:.agent-fabric/taxonomy.json::"project": "agent-fabric-fleetdeck"`*

*Observed 2026-12-05 (fabric-coordinator)*
