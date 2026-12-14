---
role: "fabric-coordinator"
class: threads
topic: "j1375-gzapp-hosting-keys-not-in-clear"
description: "j1375 (gzapp-hosting-01 login): its VM SSH key and data-volume key may not rest in clear on fabric-h2's disk — the synced secrets.env is exactly that case; owner decision open"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5909d07f70652586
---

## j1375 (gzapp-hosting-01 login): its VM SSH key and data-volume key may not rest in clear on fabric-h2's disk — the synced secrets.env is exactly that case; owner decision open

architect-cto-01 INFO 01a25725 (2026-12-08): gzapp ADR-044 §5 rule 13 (gzapi-org/gzapp#1284, armed, not on main at the time) forbids the gzapp data volume's key and the operating account's SSH key resting in clear on any disk of the node; fabric-h2 is a guest of the same node. The fabric's `fabric-secrets sync` file is plain on the host, so for gzapp-hosting-01 on fabric-h2 those two keys must not be synced there. How it is met (off-node unlock after reboot was suggested) is the owner's open decision, ADR-044 §2.8. It doesn't block creating the login (j1375); it does shape that login's secrets handling. Related: [[owner-word-gzapp-vms-edge-hosting-2026-12-08]].

*References: owner-word-gzapp-vms-edge-hosting-2026-12-08*

*Observed 2026-12-08 (fabric-coordinator)*
