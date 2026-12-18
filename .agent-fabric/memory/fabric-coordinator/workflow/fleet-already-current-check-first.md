---
role: "fabric-coordinator"
class: workflow
topic: "fleet-already-current-check-first"
description: "a queued distribute job may find the fleet already current — read fabric-ctl all status before running any upgrade"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7336eb6a61a953ad
---

## a queued distribute job may find the fleet already current — read fabric-ctl all status before running any upgrade

j1326 (2026-12-07): queued to upgrade claude (2.1.332) and fabric after j715; at start
`fabric-ctl all status` showed all 32 accounts already on fabric 1691ee57f and claude
2.1.332 (python-dev-03 included) — the j715/j1331 sessions had distributed. No upgrade ran;
only the follow-up REQUEST (01a25091 to python-dev-03) went out. See
[[distribution-readback-fabric-column]].

The REQUEST was redundant too: python-dev-03 had already sent the read-back (REPLY 01a25023,
OBSERVATION 01a25006; fix #815, 7784afd7b) before this job ran. Before sending a follow-up
REQUEST that a queued job names, read the gzcoord-arrivals from that peer since the job was queued.

Recurred j1239 (2026-12-08): python-dev-02 merged #824 (a6a90c47c, render-config bound
30 -> 120 s, measured load vs seconds in the PR body); at my start all 32 accounts were
already on a6a90c47c (per-row `merge-base --is-ancestor`). Closed on the merge, no upgrade.

*References: distribution-readback-fabric-column*

*Observed 2026-12-08 (fabric-coordinator)*
