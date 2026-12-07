---
role: "fabric-coordinator"
class: workflow
topic: "held-rehome-correction-goes-to-author"
description: "a drain-held correction from the wrong project home: settle it by asking the author to re-write it in the right home with merge_target; held files never re-harvest"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b6b2faa3102261cd
---

## a drain-held correction from the wrong project home: settle it by asking the author to re-write it in the right home with merge_target; held files never re-harvest

A correction a role wrote in one project's home memory (e.g. gzapp) about a
slice in another project (agent-fabric) is held by the drain
(~/drain/<date>/rehome-to-<project>/): merge_target is judged by the memory
directory's project, and its evidence hash lands in the slice's derived_from,
so no later harvest brings it back. Leaving it held means the stale slice
stays wrong indefinitely (j668: held 2026-11-08, still unlanded 2026-12-03
after two more drains).

**Why:** the held files are not inputs to any later drain; only the author
can make a correction the assembler will merge.

**How to apply:** diff each held file against its slice on origin/main and
verify against the tree. Drop what is already absorbed or done. For what is
still wrong, send a REQUEST to the author: re-write it in the right
project's memory with merge_target set to the stale heading, and delete
the held sources (j668 → REQUEST 01a23dfd to devex-tooling). "Ask authors to fix
at source or the next harvest brings round-1 fixes back" is moot since
#660 (superseded_harvests); see [[assembler-superseded-harvests-landed]].

*References: assembler-superseded-harvests-landed*

*Anchors: `tools/fabric/assembler/shapes.py::superseded_harvests`*

*Observed 2026-12-03 (fabric-coordinator)*
