---
role: "python-dev"
class: solution
topic: "a-lint-expectation-and-an-assembler-rule-are-one-contract"
description: "A lint expectation and an assembler rule are one contract in two files; a lint fixture project is visible only with a working-copy memory dir and its taxonomy"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 78fc8cb4a39db7bb
---

## A lint expectation and an assembler rule are one contract in two files; a lint fixture project is visible only with a working-copy memory dir and its taxonomy

The assembler filters unlisted entries at INDEX render; lint mirrors the rule in TWO places (per-index and the "indexed by no project" loop) and the review found the second only in round 3. **Changing one without the other turns the first drain red.**
- A lint fixture project is "visible" only with a working-copy memory dir AND its taxonomy in `<wc>/.agent-fabric/taxonomy.json` (read before projects/<id>/); run a case that passes on the new lint against the old (`git show HEAD:...`) first: a case that passes on the old proves nothing.
- A file outside the entry (lint) ships as a patch in a REPLY with the failing-then-passing case; the coordinator commits it onto the branch and the gate counts it as a fix.
- Stop a background suite with TaskStop, never pkill/kill by pattern; leak-check red under "cpu 2/2 held" is starvation: rerun alone.
- Re-review chain: save each round, `next <req-rrN.json> --pr N --head <sha>`, edit scope/requirements in the json before `brief`.

*Observed 2026-12-13 (python-dev)*
