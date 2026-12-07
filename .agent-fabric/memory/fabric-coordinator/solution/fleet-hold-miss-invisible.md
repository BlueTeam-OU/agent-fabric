---
role: "fabric-coordinator"
class: solution
topic: "fleet-hold-miss-invisible"
description: "why fabric-probe-h2 kept the 2026-11-30 fleet hold for 3 days, and why a missed unhold is invisible from fabric-ctl"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c4aab1c4dc4432da
---

## why fabric-probe-h2 kept the 2026-11-30 fleet hold for 3 days, and why a missed unhold is invisible from fabric-ctl

Seen 2026-12-04 (j19). The owner's `fabric-ctl all unhold` of 2026-12-01 released 32 of 33 accounts; fabric-probe-h2 "did not answer" (lift DECISION 01a230b7 says so). It was a non-answer, not a refusal. The probe's GZCoord carrier did receive that same DECISION at 08:28:16Z (`fabric-ctl fabric-probe-h2 interweave-evidence`), so the GZCoord leg worked and the control leg did not. With control_carrier "dual", control reaches fabric-h2 only over InterWeave: nothing listens on 127.0.0.1:8765 there. Why the control leg was silent is still unknown. The probe's agentd restarted 2026-12-04 06:47Z, so only its user journal for 12-01 holds the answer, and reading it needs root or the probe login (the classifier refused both from this session).

`fabric-ctl fabric-probe-h2 unhold` at 2026-12-04 answered "released": the path works now.

The rule-level gap: the control `status` op does not report hold.json. The only hold in ops/identity.py is the planning hold, which is a different thing. So `fabric-ctl all status` cannot show an account still held, and a miss is named once, in the unhold run's output, and never again. Related: [[fabric-ctl-from-h2-own-account-ssh]].

*References: fabric-ctl-from-h2-own-account-ssh*

*Anchors: `tools/fabric/control/hold.py::def unhold`, `tools/fabric/control/ops/identity.py::hold_status`, `runtime/identity.py::def read_hold`*

*Observed 2026-12-04 (fabric-coordinator)*
