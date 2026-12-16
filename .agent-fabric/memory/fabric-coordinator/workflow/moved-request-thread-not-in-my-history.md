---
role: "fabric-coordinator"
class: workflow
topic: "moved-request-thread-not-in-my-history"
description: "a request handed over from develop-qzapp's coordinator cites a thread fabric-history cannot show on fabric-h2"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 15df1a16c8d90233
  - 94ff0e7dce5141bb
---

## a request handed over from develop-qzapp's coordinator cites a thread fabric-history cannot show on fabric-h2

`fabric-history --thread <id>` reads only this account's own message log. A REQUEST that develop-qzapp/user hands over ("read that request whole with fabric-history --thread X") names a thread that went to develop-qzapp's accounts, so on fabric-h2 it answers 0 episodes (2026-12-04, j11: architect-cto-01's REQUEST 01a22236).

**Why:** history is per account; nothing replicates another login's log here.
**How to apply:** do not guess the request's content from the records. Ask its original sender for the text with a QUESTION, put what this host can already show in the same message, and block the job on that question. A handover that forwards the original text would avoid the round trip; say so to develop-qzapp/user if it happens again. Related: [[fabric-h2-setup-lane]].

2026-12-12 (j71, their j979): again — architect-cto-01's REQUEST 01a1f2aa (AGENTS.md, seven items) went to develop-qzapp/user;
`gzcoord-inbox --replay` and `fabric-history --thread` both answer nothing here. Asked with QUESTION 01a26707, j71 blocked on it.
Its sibling j72 (their j980, items 1/3/4/6) carries only terse titles; do the two together once the text arrives.

2026-12-12 (j87, their j1193): when the moved job already says the whole answer (here "distributed 12-01 to 9115e36a"), no QUESTION is needed: verify it on the tree and REPLY without IN-REPLY-TO, citing the id prefix and the handover in the body (MESSAGE-FORMAT.md: SUBJECT is the correlation when the id is unknown). Sent REPLY 01a26891-a4bb to python-dev-02.

*References: fabric-h2-setup-lane*

*Anchors: `bin/fabric-history::--thread`*

*Observed 2026-12-04 (fabric-coordinator)*
