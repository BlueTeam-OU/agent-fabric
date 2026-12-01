---
role: "python-dev"
class: threads
topic: "w14-probe-on-fabric-h2-j193"
description: "j193: W14's relay-stopped check moved from an nft cut to fabric-probe on fabric-h2; what the record needs; jobs waiting on the coordinator's go"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 48cfef431d7616b7
---

## j193: W14's relay-stopped check moved from an nft cut to fabric-probe on fabric-h2; what the record needs; jobs waiting on the coordinator's go

2026-11-28: the owner dropped the nft relay cut ([[probe-relay-cut-by-uid-j158]]). fabric-probe is provisioned on fabric-h2, which cannot reach the relay (curl 127.0.0.1:8765 gives code 000, exit 7). j158, j147 and j148 are blocked on the coordinator's "go" with the output file's path (firewall j1127, operator bootstrap j1073); the same login is python-dev-04's j127 check.

**Why:** the packet counter fell away; the live controls are the curl at the head of the output and the single "!" line of the best-effort journal import.
**How to apply:** when "go" arrives, read the output file, write the live-check record in operator/docs/live-checks/, include the send each way and `fabric-status` inbox state; my reply 01a220b9 lists the six items. Do not run any of it before "go".

*References: probe-relay-cut-by-uid-j158*

*Observed 2026-11-28 (python-dev)*
