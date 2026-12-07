---
role: "fabric-coordinator"
class: workflow
topic: "supply-target-merged-lands-on-own-pr"
description: "A supply staged for another agent's PR that merges first lands as a work commit on my own open PR; ADR amendment conflicts resolve in date order"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3904ad05e0be32db
---

## A supply staged for another agent's PR that merges first lands as a work commit on my own open PR; ADR amendment conflicts resolve in date order

j50 (2026-12-06): the bubblewrap CI/ADR-065 supply was staged for #784 (python-dev-02), which merged as 2a38b0be1 before it was delivered. It landed instead as 44c2478ce, a `Kind: work` commit on my own open #794; no message to the former owner was needed, since their part was already on main.

The staged patch (`git apply --3way`) conflicted only on ADR-065's amendment table, DIGEST and history file, against my branch's later amendment: keep both, oldest date first, then `adr.py --root . index --write` (amendment count recomputed) and `adr.py --root . check`. See [[adr-py-root-in-worktree]].

Full suite on fabric-h2 was FAILED_SUITES=1 from corpus lint on the sibling ../interweave clone's oversized slices, not this tree; `lint.py --no-siblings` clean ([[suite-red-on-sibling-lint]]).

*References: adr-py-root-in-worktree, suite-red-on-sibling-lint*

*Anchors: `docs/adr/history/ADR-065-amendments.md::bwrap is in the fabric's host contract`*

*Observed 2026-12-06 (fabric-coordinator)*
