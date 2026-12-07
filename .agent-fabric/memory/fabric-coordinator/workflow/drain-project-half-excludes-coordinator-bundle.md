---
role: "fabric-coordinator"
class: workflow
topic: "drain-project-half-excludes-coordinator-bundle"
description: "A project drain half now keeps the coordinator's own bundle: the assembler re-homes its claims to agent-fabric, and the report's watermark must land"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - 6864d804c8a435eb
  - 8580dde667bca61f
  - c0c7fd749ff92069
---

## A project drain half now keeps the coordinator's own bundle: the assembler re-homes its claims to agent-fabric, and the report's watermark must land

Since the assembler re-homes a claim whose role the project's taxonomy does not bind, the coordinator's bundle no longer needs to be left out of a project half. On 2026-12-04 (j1171, blueteam-accounting#6, drain 2026-11-29), `drain/user/blueteam-accounting.tar` was assembled at agent-fabric efaa33d22 into a project whose taxonomy binds only accountant-ee. Both fabric-coordinator claims re-homed to agent-fabric (already on main through #742). The project got no slice, no INDEX and no empty `fabric-coordinator/` directory.

**Why:** the project's `last-drain-report.json` `watermarks` is what `harvest_memory.previous_watermark` reads. Leaving the bundle out, or not landing a report-only half, makes the next harvest read the same memories again.

**How to apply:** assemble the coordinator's bundle with the others. Land the half even when it writes 0 files: the report carries the watermark. Move `fabric-ref` to the assembled-at commit in the same commit. Moving the source memories by hand is no longer needed. Related: [[drain-project-half-rerun-on-merged-fabric]], [[drain-project-half-moves-fabric-ref]].

*References: drain-project-half-moves-fabric-ref, drain-project-half-rerun-on-merged-fabric*

*Anchors: `agent-fabric:tools/fabric/harvest_memory.py::previous_watermark`*

*Observed 2026-12-04 (fabric-coordinator)*
