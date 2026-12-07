---
role: "python-dev"
class: solution
topic: "j201-agentd-interweave-window-done"
description: "j201 agentd InterWeave-alone window ran 2026-12-02 15:00-15:20Z; facts for gate 3 and the done form"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4d2cebe745b7d058
---

## j201 agentd InterWeave-alone window ran 2026-12-02 15:00-15:20Z; facts for gate 3 and the done form

j201 (REQUEST 01a23718-76da-7e55-bee5-96262aa67f1d): the drop-in `j1106-carrier.conf` set `FABRIC_CONTROL_CARRIER=interweave` on the agentd unit 15:00:13Z, removed 15:20:04Z; the REPLY 01a23770-aa00-7a00-8a00-9b0c1d2e3f05 carried the evidence, the j192 record was committed by the requester at 4bb2fadfe.

- A caller shell must export `FABRIC_CONTROL_CARRIER=interweave` itself to be off the relay while the config says dual; the unit's drop-in does not reach it.
- Anything asking within ~15 s of an agentd restart gets a refused control socket (follow-up j202).
- `presence.py` bare prints usage (exit 2); it takes `check` and the request as JSON on stdin.
- A session that starts on an already-answered job: read the thread tail (`fabric-history --thread <id>`) first, then `fabric-jobs done <id> --no-artifact "<what>"`; `switch` still wants a memory change. See [[j200-already-done-stale-job]].

**Why:** the fresh session came hours after the window; nothing was left but closing the record.
**How to apply:** check the thread and the live state before redoing a timed window.

*References: j200-already-done-stale-job*

*Anchors: `tools/fabric/control/presence.py::check`*

*Observed 2026-12-03 (python-dev)*
