---
role: "fabric-coordinator"
class: workflow
topic: "moved-request-thread-not-in-own-journal"
description: "a request handed over from another account cannot be read with fabric-history --thread here; its text is in the first addressee's journal"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - ace1b0826f13a76e
---

## a request handed over from another account cannot be read with fabric-history --thread here; its text is in the first addressee's journal

`fabric-history --thread <id> --full` reads only this login's own journal. When develop-qzapp/user
moved p2p-network-dev-01's REQUEST 01a23546 (SPIKE-004 on fabric-probe-h2) to operator-fabric-h2
(REQUEST 01a23d88-0bbe, j8) and said "read that request whole" with that command, it returned
0 episodes on 2026-12-04: the request went TO develop-qzapp/user, so only that account's journal has it.
Neither the InterWeave tree nor agent-fabric holds its acceptance.
**How to apply:** for a handed-over request, ask its original sender for the REQUEST/ACCEPTANCE text
in a QUESTION with IN-REPLY-TO the original id (done: QUESTION 01a23f53 to p2p-network-dev-01), and
block the job on it; never act from the hand-over's one-line summary. The hand-over message
should quote or attach the original's acceptance; a proposal to develop-qzapp/user if it recurs.

*Anchors: `bin/fabric-history`*

*Observed 2026-12-04 (fabric-coordinator)*
