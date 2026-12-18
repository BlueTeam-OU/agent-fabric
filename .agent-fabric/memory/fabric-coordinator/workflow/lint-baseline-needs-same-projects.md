---
role: "fabric-coordinator"
class: workflow
topic: "lint-baseline-needs-same-projects"
description: A lint baseline from a worktree outside projects/ reads 1 project; a new hygiene pattern must be measured in every sibling corpus
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4e862aa4a2ee9149
---

## A lint baseline from a worktree outside projects/ reads 1 project; a new hygiene pattern must be measured in every sibling corpus

`tools/fabric/lint.py --fabric .` lints the sibling projects' corpora only when it finds their working copies beside it. Run from a worktree under the scratchpad, it reported "1 project(s)", clean. Run from the job worktree under projects/, it also read interweave and agent-fabric-gateway and reported 32 findings, all of them theirs (j191, 2026-12-11). So run the base and the head from the same parent directory, then attribute each finding to its repository before calling it yours.

A new hygiene.json pattern turns lint red on every committed slice it matches, in every project. Before adding one, measure it over each repository's origin/main slices, ask the owner how to clean up the existing copies, and queue the other repositories' halves as their own jobs (j191 → InterWeave half j201).

*Anchors: `tools/fabric/lint.py::load_hygiene_patterns`, `policies/hygiene.json::an outside address`*

*Observed 2026-12-11 (fabric-coordinator)*
