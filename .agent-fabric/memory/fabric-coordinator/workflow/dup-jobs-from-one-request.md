---
role: "fabric-coordinator"
class: workflow
topic: "dup-jobs-from-one-request"
description: "one REQUEST can leave 2-3 jobs (auto-queued on delivery + self-added + a later session's); read fabric-history <mid> --full before working a job named after a message"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a89631e23f5565b2
---

## one REQUEST can leave 2-3 jobs (auto-queued on delivery + self-added + a later session's); read fabric-history <mid> --full before working a job named after a message

2026-12-03: j1197 (self-added 12-01 10:15Z), j1195 (queued on delivery) and j1149 all came from REQUEST 01a23113 (SPIKE-004 on fabric-probe-h2). j1149 was delivered 12-01 18:11Z (REPLY 01a232cd), but j1197 was still launched as a fresh session's job. Closed j1197 with that reply as artifact, dropped j1195. The live follow-up is j1223 (REQUEST 01a23546, install + two windows).

**Why:** a session spent its opening re-deriving work that was already sent.
**How to apply:** when a job names a message id, run `fabric-history <mid> --full` first: it shows every reply sent and the follow-ups; close duplicates before doing anything. Message bodies are not on disk elsewhere (arrivals/shown logs hold only ids). Related: [[jobs-and-switching]].

*References: jobs-and-switching*

*Anchors: `bin/fabric-history`, `bin/fabric-jobs`*

*Observed 2026-12-03 (fabric-coordinator)*
