---
role: "fabric-coordinator"
class: solution
topic: "same-evidence-new-topic-duplicate"
description: a drain lands one memory twice under two topics with one derived_from — the hygiene substitution of its name changed, the content hash did not
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5956c91d05c55880
---

## a drain lands one memory twice under two topics with one derived_from — the hygiene substitution of its name changed, the content hash did not

The evidence id (`harvest_memory.content_hash`) is over the memory's name
and body BEFORE the drain's hygiene substitution; the topic is the name
AFTER it. When a substitution changes between drains (a deployment's
name redacted on 2026-10-31, not on 2026-12-07), the same memory arrives
under a new topic with the same id, and nothing compared across topics:
kutaisi-shop-transit got `redacted-outputs-…` and `kutaisi-outputs-…`
(both ba0a60f212bb9c25; the flat solution.md recorded the old topic and
`plan_classes` moved it there).

Fixed by ADR-050 r11 A 2026-12-11 (bb4a63e61, #863): lint refuses two
slices of one role and class with an identical `derived_from` set (exact
set only: 8 partial-overlap pairs in the corpora are legitimate); the
assembler's cross-topic replace is python-dev-04's j214. The landed copy
is retired by hand (my j205), since no later drain re-brings an
unchanged memory. Read-back control: lint found the kutaisi pair with
the file restored, nothing without it.

*Anchors: `tools/fabric/harvest_memory.py::content_hash`, `tools/fabric/assembler/targets.py::plan_classes`*

*Observed 2026-12-11 (fabric-coordinator)*
