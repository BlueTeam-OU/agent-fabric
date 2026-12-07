---
role: "python-dev"
class: solution
topic: "one-claim-rewrite-and-correction-undo-j184"
description: "ADR-050 rule 11 one-claim rewrite (j184) undid a correction in the shapes suite; guards and test traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ed85a4da62d49084
---

## ADR-050 rule 11 one-claim rewrite (j184) undid a correction in the shapes suite; guards and test traps

j184 (#780, merged 2026-12-05): collisions.py widens `cue_mates` to every present section when the topic's own files hold one claim, the drain gives it one claim (`claims_of_topic` read before the loop, an owner's drop mutates `group`), and no correction was applied into those files (`shapes.corrected_here`).

**Why:** the first version broke tests/test_assemble_shapes.py (a later claim of the corrected memory replaced the correction's section); the full suite found it, my own tests had not. A lone topic in a class lives in the flat class file (author None), so a rule test needs a second topic to split the class.

**How to apply:** after a rule that replaces sections, run test_assemble_shapes and test_assemble_passes by name; mutate each condition separately (an `author is not None` guard was redundant with `agent == author`: a survivor means a redundant guard, drop it, not add a test).

*Observed 2026-12-04 (python-dev)*
