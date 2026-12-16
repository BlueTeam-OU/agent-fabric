---
role: "fabric-coordinator"
class: threads
topic: "switch-no-memory-waits-on-809"
description: "fabric-jobs switch --no-memory is not in the installed fabric until #809 merges and is distributed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1ea799c22d20f30e
---

## fabric-jobs switch --no-memory is not in the installed fabric until #809 merges and is distributed

2026-12-07 (j1345): `fabric-jobs switch --no-memory "<why>"` → "unrecognized arguments". The flag
is on python-dev-04's #809 branch (20df2415), with ADR-037 rule 10 step 1, A 2026-12-07; the
switch on PATH is main's. Until #809 merges and `fabric-ctl all upgrade fabric` runs, the memory
gate needs a real memory change. Drop this note once the flag works.

*Observed 2026-12-07 (fabric-coordinator)*
