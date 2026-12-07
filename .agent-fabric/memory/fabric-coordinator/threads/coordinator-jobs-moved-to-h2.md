---
role: "fabric-coordinator"
class: threads
topic: "coordinator-jobs-moved-to-h2"
description: "on 2026-12-06 develop-qzapp/user moved 30 coordinator jobs (no host access needed) to operator-fabric-h2; mine are j64-j92"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7c39c2022f2242a2
---

## on 2026-12-06 develop-qzapp/user moved 30 coordinator jobs (no host access needed) to operator-fabric-h2; mine are j64-j92

On 2026-12-06 the owner had develop-qzapp/user (fabric-coordinator there) move every coordinator job that needs no develop-qzapp
host, no owner step and no session state to this account (REQUEST 01a24d81, my REPLY 01a24d82). Their ids map to mine j64-j92 in
order (j571->j64 … j1289->j92); every PR that lands names both ids. j1261 (the fabric-h2 gpg wrapper) was already done 12-04.

Open edges: j86 (their j1183) needs skip.json from a develop-qzapp drain, so I use my own next drain's instead.
The gateway, gzapp, fleetdeck and blueteam-accounting working copies are not on fabric-h2 yet; clone each when its job comes up.
Each job was written days earlier: check origin/main first (their note: j892 and j1112 may already be done).

*Observed 2026-12-06 (fabric-coordinator)*
