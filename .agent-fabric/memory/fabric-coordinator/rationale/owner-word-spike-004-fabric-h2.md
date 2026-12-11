---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-spike-004-fabric-h2"
description: "owner 2026-11-28 accepted SPIKE-004's five limits as known limits for fabric-h2, scoped to the throwaway two-host-check account (j860)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a70867b6d50de1f
---

## owner 2026-11-28 accepted SPIKE-004's five limits as known limits for fabric-h2, scoped to the throwaway two-host-check account (j860)

2026-11-28, in my session (j860), the owner chose "Accept, scoped (Recommended)" in answer to my question. The question:
- It listed SPIKE-004's four deferred limits: hole-punch rates in the wild, a public VM, a carrier's CGNAT, and independently operated relay and probe services.
- It added the fifth, which the closing record left open for the owner: interface change on real hardware.
- It said that only (1) public VM and (5) interface change are live for fabric-h2. There is no relay, DCUtR, AutoNAT or Kademlia, and develop-qzapp dials directly.

The option's text: "All five as known limits for fabric-h2, only for the throwaway two-host-check account; agents move later on your word on the parity report."

**What this word does not cover:**
- It is not the 11-14 word. That one accepted only the handshake/parser exposure before ADR-0034 §7, in [[d9-public-port-fabric-h2]].
- It does not license an agent on fabric-h2.

**Found while preparing it:**
- InterWeave ADR-0055 decision 5b covers only a private overlay. Its Revisit list names "a second host reached across the open Internet (ADR-0034 §7 cleared, SPIKE-004's limits consumed)". fabric-h2 is that case, so ADR-064 rule 1's "5b's limits accepted for it" understates it. The revisit condition is InterWeave architect-cto's record, so tell them (OBSERVATION).
- The forward probe of 11-27/28 ran with the VPN up: A private-network address:22 was reachable via a private-network address, and the public address left through an outside address, a split tunnel. A dial from inside the provider's LAN, the hairpin case, is not measured.

**How to apply:** this word goes into an ADR-069 amendment on the j860 branch, beside the j1127 live check d9ffb20ae. j860 closes when that amendment is on main. Next in order: j1073, then new_agent fabric-probe, then j1072 (see [[fabric-h2-activation-plan]]).

*References: d9-public-port-fabric-h2, fabric-h2-activation-plan*

*Observed 2026-11-28 (fabric-coordinator)*
