---
role: "fabric-coordinator"
class: solution
topic: "fabric-ctl-memory-incomplete-retry-alone"
description: "fabric-ctl all memory 'incomplete' rows: the sender's agentd dropped reply parts under the fleet burst (10 s send, wedged-child kill), not InterWeave; retry that account alone"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 301676ef85fb93d4
---

## fabric-ctl all memory 'incomplete' rows: the sender's agentd dropped reply parts under the fleet burst (10 s send, wedged-child kill), not InterWeave; retry that account alone

A fleet-wide `fabric-ctl all memory` loses parts at the SENDER: agentd sends each 32 KiB part once
with a 10 s wait (control_link SEND_WAIT_S) and kills a child that does not read in 5 s
(WRITE_WAIT_S), dropping what it held; the failure is only in the sender's journal, nothing resends,
and carrier-only mode has no relay copy. Diagnosed by develop-qzapp/user, REPLY 01a2793c-9041
(2026-12-15), from its own journal; the other senders' journals are inferred, not read.

**How to apply:** an "incomplete" row means re-run that one account alone. user is contracting the
fix (paced/retried parts, or fabric-ctl re-asking for missing parts) to python-dev.

*Anchors: `agent-fabric:tools/fabric/gzcoord/carrier/control_link.py::SEND_WAIT_S`, `agent-fabric:tools/fabric/control/agentd.py::answer`*

*Observed 2026-12-15 (fabric-coordinator)*
