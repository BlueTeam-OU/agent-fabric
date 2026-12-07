---
role: "fabric-coordinator"
class: solution
topic: "carrier-switch-strands-long-readers"
description: "after a control_carrier change (e.g. #762 to InterWeave alone), a long-running `fabric-ctl all states --follow` (the Fleet Deck's) keeps the old reader — all accounts unknown, no dots, no notifications"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ba9826497e946213
---

## after a control_carrier change (e.g. #762 to InterWeave alone), a long-running `fabric-ctl all states --follow` (the Fleet Deck's) keeps the old reader — all accounts unknown, no dots, no notifications

2026-12-03: the owner saw no state dots or notifications in the Fleet Deck. The Deck's follower
(`ctl_entry.py all states --follow --json`, child of fabric-deck) had started under `dual` on 12-01, and
`state_read.use_op` is decided once at start. After #762 no control agent posts on the relay, so every row went
stale and read `unknown`. To reproduce: `FABRIC_CONTROL_CARRIER=dual fabric-ctl all states` gives 33/33 unknown.

Fix in place: kill the follower by exact pid. The Deck restarts it (fabric_deck.py WATCH_BACKOFF_S), and the
new one reads by the op for every host, fabric-h2 included. Lasting fix requested from python-dev-03 (REQUEST
01a23945-4f15). Gate 3's read-back only started fresh processes, so it could not see this. After any carrier
switch, restart or check the long-lived readers.

*Anchors: `tools/fabric/control/state_read.py::use_op`, `runtime/control/config.json::control_carrier`*

*Observed 2026-12-03 (fabric-coordinator)*
