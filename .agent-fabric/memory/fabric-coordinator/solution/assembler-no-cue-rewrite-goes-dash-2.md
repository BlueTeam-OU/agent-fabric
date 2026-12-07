---
role: "fabric-coordinator"
class: solution
topic: "assembler-no-cue-rewrite-goes-dash-2"
description: "a drain shows <topic>-2.md repeating a topic's sections — the same agent rewrote its memory under a heading sharing no cue"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c39becdf1564db38
---

## a drain shows <topic>-2.md repeating a topic's sections — the same agent rewrote its memory under a heading sharing no cue

When a drain writes `<topic>-2.md` beside `<topic>.md` with the same `###`
sections, the agent rewrote its own memory under a new `##` heading that
shares no cue with the landed one (`slices.shares_cue`): `collisions.py`
only treats a same-agent claim as a retitle when `cue_mates` is non-empty,
so the new text lands as a new section and spills into a second part.
Seen in the interweave drain of 2026-12-04 (interweave 4f7eea0f8, five
language-culture-en topics), resolved by hand: remove the old file, then
assemble again.

ADR-050 rule 11 was amended on 2026-12-04 (4ec8e56de): a single-claim topic
written by one agent is replaced by that agent's new claim, whatever the
cue. Built by python-dev-04 in 94e11c7c1 (j184, #780 merged, fleet at
1b425c92e on 2026-12-05): the agent's one-claim topic is replaced as
"SUPERSEDED, same agent". Two exceptions stay on the cue test (ADR-050 r11,
62e1a968f): a topic an earlier correction was applied into, and a drain
giving the topic more than one claim; a flat class file never matches. A
`-2` after 2026-12-05 outside those is a regression. The test
`test_a_memory_rewritten_under_a_heading_with_no_shared_cue_replaces_its_single_claim`
passed on main and failed on the pre-fix collisions.py (read back 2026-12-05).

*Anchors: `tools/fabric/assembler/collisions.py::cue_mates`, `tools/fabric/assembler/slices.py::shares_cue`*

*Observed 2026-12-05 (fabric-coordinator)*
