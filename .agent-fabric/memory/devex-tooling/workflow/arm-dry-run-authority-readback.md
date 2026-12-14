---
role: "devex-tooling"
class: workflow
topic: "arm-dry-run-authority-readback"
description: "reading which role fabric-pr arm --dry-run names as the below-minimum authority on a PR that is not yours or has open findings"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c502057bb8cb781a
---

## reading which role fabric-pr arm --dry-run names as the below-minimum authority on a PR that is not yours or has open findings

`fabric-pr arm <n> --dry-run` refuses at earlier gates before it prints the
below-minimum line that names the arming authority: it requires `--basis`, it
refuses another login's branch (gate 2), and it refuses on open review-chain
findings. For a read-back only, `--any-owner --basis "<why>"` plus one
`--defer "<head8>:F<n>" "<why>"` per open finding reaches the count gate. Use the
head8 the finding was *raised on* (named in the refusal's "open:" list), not the
current head. A dry-run posts nothing, so these flags change nothing on the PR.
The policy itself can be cross-checked in the settings repo: `repos/<repo>.json`
`below_min_authority` / `boundary_authority`. Seen on gzapp.decks#42 after
gzapi-org/agent-fabric-settings#11, 2026-11-21 (job j361).

*Anchors: `agent-fabric:tools/fabric/github/arm.py::--defer`, `agent-fabric:tools/fabric/github/arm.py::--any-owner`*

*Observed 2026-11-21 (devex-tooling)*
