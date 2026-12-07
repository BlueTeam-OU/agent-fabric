---
role: "python-dev"
class: solution
topic: "j287-wedged-tally-merged-771"
description: "j287 #771 — wedged tally in Child.settle; clear it where the answer arrives, never in a late settle; arm needs AUTHORIZES header"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eef0edbc523d7914
---

## j287 #771 — wedged tally in Child.settle; clear it where the answer arrives, never in a late settle; arm needs AUTHORIZES header

#771 merged 2026-12-03 (control_link.py Child). A timeout counts toward WEDGED_AFTER only if no outbound/refusal arrived since that send was created (`Send.started` vs `_answered_at`); `_resolve` clears `_timeouts`; settle never clears on ok or on an excused timeout, because settles run late and out of order across threads (send_to settles in address order against one deadline) and a late clear wipes newer timeouts. Wedge decision + reset in one lock section.

**Why:** round 1 and 2 each found a late-settle reset; the fix is where the tally is cleared, not how it is compared.
**How to apply:** for any "N in a row" counter fed by concurrent waiters, clear it at the event, not at the waiter. Plant mutations on each clearing site (the last, the in-lock wedge reset, stayed unpinned: carried F3).

Arming below the minimum: the coordinator's word as a REPLY is not enough; `fabric-pr arm --authorization <id>` needs a header line `AUTHORIZES: owner/repo#N@head8` (ask for a DECISION/REPLY carrying it, `gzcoord-compose --authorizes`). A review report posts only as a bare `fabric-pr post-review N < /literal/path`; `fabric-review save`/`next` also run as separate bare calls (the hook refuses `cd &&`, `2>&1`, `$S`).

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::_answered_at`*

*Observed 2026-12-03 (python-dev)*
