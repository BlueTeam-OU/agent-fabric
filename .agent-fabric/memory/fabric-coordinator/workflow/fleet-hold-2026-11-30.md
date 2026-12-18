---
role: "fabric-coordinator"
class: workflow
topic: "fleet-hold-2026-11-30"
description: "CLOSED: owner 2026-11-30 fleet + host develop-qzapp shutdown, every account held (fabric-ctl all hold, DECISION 01a22bf9-44c9); unheld 2026-12-01"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 138bdc289ed82682
  - bf0ec24fdc22363d
---

## CLOSED: owner 2026-11-30 fleet + host develop-qzapp shutdown, every account held (fabric-ctl all hold, DECISION 01a22bf9-44c9); unheld 2026-12-01

The owner, 2026-11-30 ~11:20Z: "turn off the fleet, let agents finish the current job then we
will shutdown fleet and this host". Instrument, since the 10-28 one was prose only: broadcast
DECISION 01a22bf9-44c9-72b2-852f-b01bae22c704 plus `fabric-ctl all hold --decision <id>` (all 32
accounts held; switch/start/fabric-fresh --job refuse). At ~11:50Z the owner said shut down once
my subagent finished, leaving architect-cto-01's j919 active (idle, not running anything).

Order that worked: push my work + `fabric-jobs pause`; `fabric-ctl all harness-stop` (skips own);
`fabric-ctl all presence` → only me; my session was in ptyxis, not herdr; `fleet-deck stop`;
`agent-fabric-fleetdeck server stop`; then `fabric-ctl all control-stop`. A hold does not let
`fabric-jobs start` close a queued job (j1185, the #743 arm word, done but left queued).

Closed: the fleet was unheld on 2026-12-01. Related: [[fleet-hold-2026-10-28]], [[fleet-shutdown-procedure]].

*References: fleet-hold-2026-10-28, fleet-shutdown-procedure*

*Anchors: `tools/fabric/control/ctl.py::hold`*

*Observed 2026-11-30 (fabric-coordinator)*
