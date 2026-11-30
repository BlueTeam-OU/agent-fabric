---
role: "fabric-coordinator"
class: solution
topic: "roster-row-needs-fleet-rerender"
description: "a new InterWeave roster row reaches no peer until each account's config.yaml is re-rendered: fabric-ctl all interweave-start after the roster PR is distributed"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9384f70eaf47739a
---

## a new InterWeave roster row reaches no peer until each account's config.yaml is re-rendered: fabric-ctl all interweave-start after the roster PR is distributed

Daemons read `~/.config/interweave/profiles/gzcoord/config.yaml`, which is rendered from `runtime/interweave/roster.json` only at an `interweave-start`, not by `upgrade fabric`. On 2026-11-28, after accountant-ee-blueteam-ou's row (#726, port 47131) merged, `fabric-ctl all status` printed "InterWeave: not sent to …accountant… (the daemon refused it: peer-untrusted)". Every config was dated 11-26, and a fresh `gzcoord-carrier render-config` held the new PeerId. `fabric-ctl all interweave-start` replied "re-rendered" for 29 pairs: a running pair whose render differs is restarted onto it (carrier_install.py THE START step 3). Afterwards the accountant answered over InterWeave. The replies that queued during the outage landed in one burst as `no-waiter` in control-arrivals.jsonl.
How to apply: after any roster PR lands, upgrade fabric, then `fabric-ctl all interweave-start`, then read back with `fabric-ctl all interweave` and one control op to the new login.

*Observed 2026-11-28 (fabric-coordinator)*
