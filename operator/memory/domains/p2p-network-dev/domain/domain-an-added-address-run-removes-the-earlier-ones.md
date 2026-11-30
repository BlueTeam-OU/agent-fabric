---
role: "p2p-network-dev"
class: domain
topic: "domain-an-added-address-run-removes-the-earlier-ones"
description: "A repeated device case that adds the far end's address must remove every earlier added address for that peer: each run listens on a new port and stale ones are dialled at start"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 107956c6272e95f5
---

## A repeated device case that adds the far end's address must remove every earlier added address for that peer: each run listens on a new port and stale ones are dialled at start

The Android `added_address` case (tests/android-e2e-cases/src/pairing.rs) adds the far phone's
listen address to the bootstrap overlay, which the embedded host persists under its root. Each run's
far end listens on a new port, so without cleanup the overlay accumulates one stale address per run,
and every one of them is dialled at the next start. Fix 96c2a52b (2026-10-24): the case removes
EVERY earlier added address for that peer before adding the new one. It also holds for 5 s
(`hold_ms`), so the far end sees the connection before the runtime stops.

Rule: a test that writes persistent peer state on a device must clear what earlier runs wrote, or
run N proves something different from run 1.
Related: [[j66-stage-21-device-rows]].

*References: j66-stage-21-device-rows*

*Observed 2026-11-20 (p2p-network-dev)*
