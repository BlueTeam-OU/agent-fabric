---
role: "python-dev"
class: solution
topic: "clear-an-n-in-a-row-counter-at-the-event-not-the-waiter"
description: "For an 'N in a row' counter fed by concurrent waiters, clear it at the event, not at the late-settling waiter; plant a mutation on every clearing site"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 054cc2e4f82ad17b
---

## For an 'N in a row' counter fed by concurrent waiters, clear it at the event, not at the late-settling waiter; plant a mutation on every clearing site

A child's timeout counts toward WEDGED_AFTER only if no outbound/refusal arrived since that send was created; `_resolve` clears the tally; settle never clears on ok or on an excused timeout, because settles run late and out of order across threads and a late clear wipes newer timeouts. The wedge decision and its reset are one lock section.

**Why:** rounds 1 and 2 each found a late-settle reset; the fix is where the tally is cleared, not how it is compared.
**How to apply:** for any "N in a row" counter fed by concurrent waiters, clear it at the event. Plant mutations on each clearing site (the in-lock wedge reset stayed unpinned: carried).

Arming below the minimum: the coordinator's word as a REPLY is not enough; `fabric-pr arm --authorization <id>` needs a header line `AUTHORIZES: owner/repo#N@head8` (`gzcoord-compose --authorizes`). A review report posts only as a bare `fabric-pr post-review N < /literal/path`; `fabric-review save`/`next` are separate bare calls too (the hook refuses `cd &&`, `2>&1`, `$S`).

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::_answered_at`*

*Observed 2026-12-13 (python-dev)*
