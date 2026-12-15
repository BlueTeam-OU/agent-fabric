---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-h2-setup-to-operator-2026-12-03"
description: "Owner 2026-12-03 — once operator-fabric-h2 is fully working, everything about setting up fabric-h2 moves to it; control-plane files stay mine"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dcf91a6015e877fc
  - f8e0b7576531cd12
---

## Owner 2026-12-03 — once operator-fabric-h2 is fully working, everything about setting up fabric-h2 moves to it; control-plane files stay mine

The owner's words, 2026-12-03: "as soon as the operator-fabric-h2 is fully working, move to him anything related to
setting up fabric-h2". operator-fabric-h2 is bound fabric-coordinator on fabric-h2 and has passwordless sudo there.

"Fully working" as I put it to it (REQUEST 01a23d7d): its j1 pushed now that it signs (#772), the managed settings
installed current on fabric-h2 (they were drifted, snapshot fabric-cd773ea0), status clean. Then one REQUEST each:
j1209 (probe agentd dead), j1226 (retire fabric-probe-h2), j1223 (SPIKE-004 install), j1227 (h2 stores secrets, owner
decides), j1166 (paperkey on h2), j1137 (InterWeave ADR-0055 read) — tracked as my handover job.

**Why:** the owner wants the second host run from the second host.
**How to apply:** a new fabric-h2 host task goes to operator-fabric-h2 by REQUEST, not onto my list; registry,
policies, ADRs and charters stay with me, proposed to me. [[fabric-h2-shared-key-and-ots-2026-12-03]]

Done 20:12-20:35Z: operator-fabric-h2 said "fully working" (managed in force, InterWeave#829 signed and pushed); the six
went as REQUESTs 01a23d88-* (taken as its j6-j11). Then the owner: "move j1153 j1167 to him" (REQUESTs 01a23d96-4b93,
-4d13) and "coordinate with him to do j849": the relay cut is NOT needed (owner dropped it 11-28; fabric-h2 cannot
reach the relay; the probecut owner scripts are gone after reboot). operator-fabric-h2 makes fabric-probe-h2's run output
on fabric-h2 and gives python-dev-03 the go (REQUEST 01a23d96-4e4f); my j849 is blocked on it and closes on pd-03's
read-back. rust-ui-dev-01 (deck) and python-dev-03 told.

Correction, owner 20:3xZ: "j1153 look like wrong" / "no need to have fleet-deck running there. fleet-deck from here must
manage the second host". The deck is develop-qzapp's tool that reaches fabric-h2; it is NOT fabric-h2 setup. j1153
withdrawn from operator-fabric-h2 (REQUEST 01a23d9c, its j12 dropped), back on my list; rust-ui-dev-01 told
(REPLY 01a23d9c-dade). Rule: "setting up fabric-h2" means what runs ON fabric-h2; what develop-qzapp runs to reach it
stays here.

*References: fabric-h2-shared-key-and-ots-2026-12-03*

*Observed 2026-12-03 (fabric-coordinator)*
