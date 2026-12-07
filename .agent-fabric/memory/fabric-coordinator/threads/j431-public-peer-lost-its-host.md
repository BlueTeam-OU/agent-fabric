---
role: "fabric-coordinator"
class: threads
topic: "j431-public-peer-lost-its-host"
description: "j431 (InterWeave peer on a public address): its SPIKE-004 public-VM row ran on fabric-probe-h2:47199, which was stripped 2026-12-05; a new host is needed before it resumes"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e70abddaef615619
---

## j431 (InterWeave peer on a public address): its SPIKE-004 public-VM row ran on fabric-probe-h2:47199, which was stripped 2026-12-05; a new host is needed before it resumes

j431's planned run (SPIKE-004 public-VM row, p2p-network-dev-01 j248) used fabric-probe-h2 on fabric-h2, port 47199. operator-fabric-h2 stripped that login on the owner's word, 2026-12-05 ~20:55Z (REPLY 01a24803): units off, home emptied, locked, store archived. Its daemon no longer listens; the roster row (agent 01a226fd) and the registry placement are dropped under j1288.

j431 is paused (low). Before resuming it, ask p2p-network-dev-01 what j248's public-VM row now runs on. operator-fabric-h2 is the only login left on fabric-h2, and making it a public peer needs the owner's word (see [[fabric-h2-activation-plan]]).

*References: fabric-h2-activation-plan*

*Observed 2026-12-05 (fabric-coordinator)*
