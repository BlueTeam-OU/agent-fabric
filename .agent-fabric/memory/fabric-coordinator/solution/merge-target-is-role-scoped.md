---
role: "fabric-coordinator"
class: solution
topic: "merge-target-is-role-scoped"
description: "a merge_target (correction or body-less retire) only resolves a heading in the writing agent's own role's slices or shared; another role's stale section needs that role to write it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - de4fde0567004d49
---

## a merge_target (correction or body-less retire) only resolves a heading in the writing agent's own role's slices or shared; another role's stale section needs that role to write it

`tools/fabric/assembler/targets.py::resolve_targets` looks up a claim's
`merge_target` in `slice_candidates(run, role, …)` / `topics_on_disk(run, role, …)`,
where `role` is the harvested agent's role. A fabric-coordinator memory naming a
heading under `.agent-fabric/memory/devex-tooling/` lands in
`merge_target_unresolved` and is written as a new topic of its own, retiring nothing.
So to retire another role's stale section (ADR-050 rule 7, body-less merge_target
memory), send a REQUEST to one holder of that role with the exact heading, then
drain its bundle. Hand-deleting a slice section is not the path ("never edit the slice").

Seen 2026-12-07 in j65 (role-minimum-typed-trailer, REQUEST 01a24d8b to
develop-qzapp/devex-tooling). Related: [[assembler-no-cue-rewrite-goes-dash-2]].

*References: assembler-no-cue-rewrite-goes-dash-2*

*Anchors: `tools/fabric/assembler/targets.py::def resolve_targets`*

*Observed 2026-12-06 (fabric-coordinator)*
