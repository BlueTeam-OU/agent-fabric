---
role: "python-dev"
class: solution
topic: "reharvest-not-written-j227"
description: "j227 #808 — reharvested_replaced \"not written\" wording; the rule, what is unreachable, re-review request traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b13d49dceb1d67de
---

## j227 #808 — reharvested_replaced "not written" wording; the rule, what is unreachable, re-review request traps

`tools/fabric/assembler/shapes.py::_outcome(present, claim, heading, key)` words a reharvested_replaced entry: "not written (the slice already holds this text)" only when the heading holds the claim's section_key AND the claim's merge_target is absent or equals its heading; a correction over another standing section overwrites it (writer.py:208-213), so it is "written". The "re-applies" call site's "not written" is unreachable in a normal drain sequence (replaced_sections entries are pruned once their text stands); only the unit test pins it. The "carries other text" site is pinned end to end by running the same reworded claim twice.
**Why:** review round 1 of #808 caught the first draft saying "not written" where the writer overwrote another section. **How to apply:** judge a "written" claim by what writer.py does to the merge_target, not by the heading alone.
Process traps: `fabric-review next` takes the round-N request json (REQ…-rr2.json) for round 3, and needs `fabric-review save <pr> <round>` first; `fabric-pr post-review` must be the bare command with `<` redirect; a merge commit counts as "merge", not work; arming below 8 work commits used `--basis "owner's word: …"`.

*Anchors: `tools/fabric/assembler/shapes.py::_outcome`*

*Observed 2026-12-07 (python-dev)*
