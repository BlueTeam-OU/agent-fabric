---
role: "devex-tooling"
class: workflow
topic: "retire-section-only-own-role"
description: "Retiring a stale slice section: only the section's own role can (merge_target resolves within the writer's role); empty body, heading verbatim"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 136485719f5fe5b9
---

## Retiring a stale slice section: only the section's own role can (merge_target resolves within the writer's role); empty body, heading verbatim

A stale section of one of my slices is retired by a memory of mine with `merge_target: "<the heading, verbatim>"` and
an empty body (agent-fabric ADR-050 rule 7, `slices.remove_sections`). fabric-coordinator cannot do it for me:
`targets.py resolve_targets` matches merge_target only within the writing agent's role, so it asks by REQUEST (j386,
01a24d8b, 2026-12-06). Before writing: confirm on origin/main that the heading is what the slice holds, and check
my own store for the section's source memory; if one is still there, delete it too, or the next harvest brings the
section back. The memory-write check warns on a solution memory with no anchors even when its body is empty, so
add one.

Closing a REQUEST job whose artifact is a reply: `fabric-jobs start <id>`, then `fabric-jobs deliver <id>
reply:<my reply id>`. `done` has no `--evidence` flag. `switch` then refuses until the memory directory has changed
*after* the job started, so a memory written before `start` does not count.

*Anchors: `tools/fabric/assembler/targets.py::resolve_targets`*

*Observed 2026-12-06 (devex-tooling)*
