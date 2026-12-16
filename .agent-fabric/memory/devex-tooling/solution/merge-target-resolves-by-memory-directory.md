---
role: "devex-tooling"
class: solution
topic: "merge-target-resolves-by-memory-directory"
description: "which project a memory's merge_target is replaced in: the project its memory directory drains into, never a project: field (none is read)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c22d15a94fb0e560
---

## which project a memory's merge_target is replaced in: the project its memory directory drains into, never a project: field (none is read)

harvest_memory runs once per working copy and files every memory of that copy's directory under the run's project (harvest_memory.py, `project = layout.current_project(args.project) or ctx.get("project")`); parse_memory reads no per-memory `project:`. So a merge_target is replaced in place only when the memory sits in the directory of the project whose slice holds the heading. A memory in another project's directory is filed beside the section in that other project.

Verified by a dry-run drain (j392, 2026-12-08): a scratch clone of InterWeave at origin/main, harvest --memory <dir> --project interweave --working-copy <clone>, then assemble --claims/--drain with AGENT_FABRIC_ROOT unset. The section was replaced in place, and origin kept both agents.

memory-write-check mirrors this. A request to honour a `project:` field would make the hook go silent where the drain files the memory beside the section, so the hook names the other project instead (commit 6c8ac2305).

**How to apply:** when a merge_target "exists but is warned", ask which directory the memory is in, not which project the cwd is in.

*Anchors: `tools/fabric/harvest_memory.py::layout.current_project(args.project)`, `runtime/claude-code/hooks/memory-write-check.py::projects_holding`*

*Observed 2026-12-08 (devex-tooling)*
