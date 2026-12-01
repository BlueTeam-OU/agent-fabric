---
role: "fabric-coordinator"
class: threads
topic: "carrier-record-soak-read-2026-11-19"
description: "how the fleet carrier-record day soak was judged (j947), and the one relay-only TO-ROLE send it left open"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0af06993dd313c22
---

## how the fleet carrier-record day soak was judged (j947), and the one relay-only TO-ROLE send it left open

j947 read the soak (window 2026-11-18T13:18Z..2026-11-19T13:17Z) on commit e03fbd6b9, docs/live-checks/2026-11-19-carrier-record-soak.md: 441 pairs, IW 436, all 1076 delivery records `done`, no blocked; set_at of all 30 ≤ 13:17:08Z (no step back).

Method lessons:
- `stranded` in `fabric-ctl all interweave` is a point-in-time count (>600 s now), not the window; count states in the collection's deliveries.jsonl instead.
- parity needs the collection to reach MARGIN_S (1 h) past the window's end: collect only after window end + 1 h, lead edge wide (a day).
- relay "misses" in carrier-record are mostly addressees not reading the relay; a sender backfill `present` proves the relay holds it since #651 (ledger `id` only on relay 2xx).
- the `interweave` op does not report roster verification; only indirect evidence exists.

01a1f03b traced by python-dev-01 (REPLY 01a1f431): carrier did not accept, relay mirror took a copy, exit 3 by design; cause on the sender unread. A primary failure leaves no durable line: REQUEST 01a1f433 to python-dev-01 adds `as: primary` to gzcoord-mirror.jsonl + parity cause; carrier-only rung waits on it.

Closed 2026-11-21: #673 (python-dev-01 j264, f73f9611) answered 01a1f433 — `as: primary` line in gzcoord-mirror.jsonl, parity reads it; fleet on d8c876e4. Note appended to the soak record (fd76ca963 on the j947 branch); j1026 folds that branch onto #676 because a session may not push another job's copy. Gate 2's remaining items (outage drill, two accounts carrier-only through an hour's relay stop, W12 read-back) live under j918.

*Observed 2026-11-19 (fabric-coordinator)*
