---
role: "fabric-coordinator"
class: workflow
topic: "drain-project-half-excludes-coordinator-bundle"
description: "A project drain half leaves out the coordinator's own bundle when that project's taxonomy binds no fabric-coordinator; move the memories to agent-fabric's memory instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6864d804c8a435eb
  - 8580dde667bca61f
---

## A project drain half leaves out the coordinator's own bundle when that project's taxonomy binds no fabric-coordinator; move the memories to agent-fabric's memory instead

The coordinator's harvest files a memory under whatever project's working copy it was written in. For blueteam.ee (#17, review F1–F3) and gzapi.ge (#33, j658, 2026-11-09), user/<project>.tar held only agent-fabric knowledge, such as the owner's standing word on arming drain PRs. Neither taxonomy binds fabric-coordinator.

**Why:** a slice about the fabric's tools does not belong in a project's corpus. The review caught it on blueteam.ee.

**How to apply:** before assembling a project half, list `drain/user/<project>.tar`'s claims. If they are about the fabric, move the source memories into `~/.claude/projects/-home-user-projects-agent-fabric/memory/` (anchors without the `agent-fabric:` prefix) and remove them from the project memory. Then assemble from the other bundles only, with `tools/fabric/assemble.py` run from a detached agent-fabric worktree at the fabric-ref. Leave the bundle out even when it holds no claim. On 2026-11-19, blueteam.ee's user bundle (drain 2026-11-17) had 0 claims and its one candidate was rejected, but assembling it still wrote an empty `fabric-coordinator/` INDEX.md and crossref.json, and the report listed the role. blueteam.ee #18 left it out, as ede9e34 did. Related: [[j650-drain-2026-11-08]], [[drain-procedures]].

*References: drain-procedures, j650-drain-2026-11-08*

*Anchors: `tools/fabric/assemble.py::--working-copy`*

*Observed 2026-11-19 (fabric-coordinator)*
