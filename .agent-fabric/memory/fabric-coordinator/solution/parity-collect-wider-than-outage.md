---
role: "fabric-coordinator"
class: solution
topic: "parity-collect-wider-than-outage"
description: "gzcoord-carrier parity reports false InterWeave misses when the collection edge is narrower than an outage before the window"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2bdbf494b0e0d663
---

## gzcoord-carrier parity reports false InterWeave misses when the collection edge is narrower than an outage before the window

`gzcoord-carrier parity` puts a pair in the window by its FIRST copy in the collected files. If
`fabric-ctl all interweave-evidence --since` starts only an hour before the window and an
addressee was away longer (host off, watch given up), the InterWeave copy falls before the
collection, the late relay copy lands inside the window, and the pair reads as an InterWeave
miss "the sender recorded no InterWeave delivery". On 2026-11-18 a one-hour edge gave 4 such
false misses (the 11-15 drill's pairs to language-culture-en, host off 08:00-21:10); collecting
from 11-14 gave 0. Collect from well before any outage near the window's start; keep the narrow
run as the control. Record: docs/live-checks/2026-11-18-interweave-parity.md (j794).

A relay copy that comes again a day later (01a1db67-e363) is traced in the account's
`shown.jsonl` (shown once?) and `acks.jsonl` (acked quiet?), with `watch.jsonl` for the restart.

*Anchors: `tools/fabric/gzcoord/carrier/parity.py::the sender recorded no InterWeave delivery`*

*Observed 2026-11-18 (fabric-coordinator)*
