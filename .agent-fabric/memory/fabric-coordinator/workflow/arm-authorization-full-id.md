---
role: "fabric-coordinator"
class: workflow
topic: "arm-authorization-full-id"
description: "fabric-pr arm --authorization needs the full MESSAGE-ID; a short prefix fails to resolve"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: blueteam.brand
    working_copy: blueteam.brand
derived_from:
  - 3f66d46902a9f6d3
---

## fabric-pr arm --authorization needs the full MESSAGE-ID; a short prefix fails to resolve

`fabric-pr arm <n> --authorization 01a` failed on 2026-12-04 (blueteam.brand#9): "could not be read from the journal or the relay (gzcoord-inbox --replay exit 1)". The full id `01a23e27-3f57-765f-9b78-0236ef420c6d` passed at once.

**Why:** the authorization lookup matches the whole MESSAGE-ID, not a prefix, even though job notes and handoffs abbreviate it.

**How to apply:** pass the full UUIDv7 from the REPLY's MESSAGE-ID line (grep it from interweave/inbox.jsonl in the agent state dir) and write the full id in job notes. A finding deferred at arm time also goes in as `--defer "<head8>:F<n>" "<why>"` on that same arm call. Related: [[blueteam-brand-arm-no-ci]].

*References: blueteam-brand-arm-no-ci*

*Anchors: `agent-fabric:tools/fabric/github/arm.py::--replay <id>`*

*Observed 2026-12-03 (fabric-coordinator)*
