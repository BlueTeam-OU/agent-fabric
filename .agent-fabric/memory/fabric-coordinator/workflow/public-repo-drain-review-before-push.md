---
role: "fabric-coordinator"
class: workflow
topic: "public-repo-drain-review-before-push"
description: "A drain half for a PUBLIC repository (agent-fabric, InterWeave, agent-fabric-fleetdeck) is blind-reviewed from the local commit BEFORE any push; a pushed branch stays readable via refs/pull/N/head"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 70430414f42e3e35
---

## A drain half for a PUBLIC repository (agent-fabric, InterWeave, agent-fabric-fleetdeck) is blind-reviewed from the local commit BEFORE any push; a pushed branch stays readable via refs/pull/N/head

The 2026-12-14 drain pushed agent-fabric's half twice (#895, #897) before its blind review, and both reviews
found company and host-internal facts in slices (contract reviews, balances, host weaknesses, which token reaches
which private repository). The owner closed both (2026-12-15); deleting the branch does not erase the commits,
which stay reachable through refs/pull/N/head until GitHub Support purges them (j316).

**Why:** agent-fabric, InterWeave and agent-fabric-fleetdeck are public; every other managed repository is private.
An agent's agent-fabric memory is written from its agent-fabric working copy, so company matters land in the public
corpus unless the author writes them from a private working copy.

**How to apply:**
- `fabric-review brief` reads the local range (origin/main..HEAD): commit, review, fix, and push only a clean head.
- The brief for a public half carries "no company's or host's internal facts" and that threat model.
- `assemble.py --hold` takes only keys the run's bundle carries (else it refuses); a per-bundle list
  (~/drain-wc/2026-12-14/hold-for.py). A hold does NOT retire a slice already on main: the author writes an
  empty-body `merge_target` retire memory, re-harvested before the re-run.
- Ask the author to strip or move at source and re-harvest that account; never edit a slice.

*Anchors: `tools/fabric/assembler/intake.py::hold_back`*

*Observed 2026-12-15 (fabric-coordinator)*
