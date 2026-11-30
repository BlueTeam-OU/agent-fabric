---
role: "fabric-coordinator"
class: solution
topic: "upgrade-iw-leg-readback-arrivals"
description: "How to check that a fleet upgrade's InterWeave leg got every reply — count ctl reply rows per carrier in the operator's control-arrivals.jsonl; an all-current run proves nothing"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f589f01bb45a1c18
---

## How to check that a fleet upgrade's InterWeave leg got every reply — count ctl reply rows per carrier in the operator's control-arrivals.jsonl; an all-current run proves nothing

To check that `fabric-ctl all upgrade fabric` collected every reply over InterWeave, read the operator's own
`~/.local/state/agent-fabric/agents/<login>/control-arrivals.jsonl`. Group the rows with who=ctl, kind=reply and
op=upgrade by in_reply_to and carrier. Pair the counts with the agentd journal
(`journalctl --user -u agent-fabric-agentd`, "the fabric moved"), which shows whether the operator's agentd restarted
during the run. A run where every account is already current restarts nothing and does not exercise the fix.

j868 read-back on 2026-11-22: 47 runs since 2026-11-15 05:52Z got 30/30 replies over InterWeave, including runs where the
operator's agentd restarted (#594 hold), recorded in docs/live-checks/2026-11-22-fleet-upgrade-interweave-leg-collects.md
on #689. One gap remains, and fabric-ctl reports it: a run started within seconds of the operator's agentd exiting finds no
socket and goes by relay alone, and the agents' InterWeave copies then log `no-waiter`. Wait for the agentd to come back
before starting the next run. A `fabric-probe` reply by relay alone is normal.

*Anchors: `tools/fabric/control/ctl.py::_second_carrier`, `tools/fabric/control/agentd.py::ctl_hold`*

*Observed 2026-11-22 (fabric-coordinator)*
