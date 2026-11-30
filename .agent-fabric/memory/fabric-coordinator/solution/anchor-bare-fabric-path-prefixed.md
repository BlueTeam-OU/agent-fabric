---
role: "fabric-coordinator"
class: solution
topic: "anchor-bare-fabric-path-prefixed"
description: "how the assembler treats a bare agent-fabric/<path> anchor in a project's bundle (InterWeave #735 F4, j1000)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4f1c5aea47a7e826
---

## how the assembler treats a bare agent-fabric/<path> anchor in a project's bundle (InterWeave #735 F4, j1000)

In a project's bundle, a claim's bare `agent-fabric/<path>` anchor that names nothing in the
project's own tree and resolves in the control plane's tree is rewritten to
`agent-fabric:<path>` before pairing, so a stale bare copy never replaces the corpus's resolving
prefixed anchor (`prefix_fabric_anchors` in `tools/fabric/assembler/anchorkeep.py`, 782353e38,
BlueTeam-OU/agent-fabric#682, built by python-dev-03 j176). Controls kept: one that resolves bare
in the project stays as written; one that resolves nowhere is left to pairing and anchors_lost;
the control plane's own bundle never rewrites its bare anchors.

Not yet read back: the four InterWeave slices #735 F4 named are repaired only by the next
InterWeave drain — check their `*Anchors:*` lines and the report's anchors_lost then.

*Observed 2026-11-22 (fabric-coordinator)*
