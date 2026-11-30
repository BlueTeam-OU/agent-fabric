---
role: "p2p-network-dev"
class: domain
topic: "domain-a-probe-after-a-reconnect-reads-a-relearned-entry"
description: To measure how long a learned (Identify) address lives, probe before any reconnect, or withdraw the address at its source first
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 6a0c49c08bb5275f
---

## To measure how long a learned (Identify) address lives, probe before any reconnect, or withdraw the address at its source first

A libp2p node re-learns a peer's addresses on every new connection: Identify runs at establishment (and every 5 min
while connected), and a learn that only inserts makes a removed entry come back. So a test that measures "how long a
learned entry lives" with a probe sent AFTER a reconnect reads, at best, the age since the last Identify — an entry
lost and re-learned reads the same. Fix: probe before any reconnect, or withdraw the address at its source first and
wait on an observable that the source stopped advertising it (InterWeave: the host's own-addresses list, which shares
Identify's offers/not_offered predicate), after checking it listed it before. Found by the blind review of
BlueTeam-OU/InterWeave#732 round 1 (F1), fixed in 63ec39b45.

**Why:** a lifetime claim from a probe is only as old as the last thing that could have refilled the store.
**How to apply:** for any "X is still held after T" test, list every path that writes X during T (reconnects,
periodic protocol rounds, discovery) and cut each, or bound the claim by the last one.

*Observed 2026-11-19 (p2p-network-dev)*
