---
role: "fabric-coordinator"
class: workflow
topic: "adr-merge-same-day-amendments-recount"
description: "merging origin/main when both sides amended the same ADR — git merges the amendment count silently to one side's value; recount README and index.json by hand"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c35836bf82b65739
---

## merging origin/main when both sides amended the same ADR — git merges the amendment count silently to one side's value; recount README and index.json by hand

When main and my branch each add one amendment to the same ADR, git
conflicts on the record's table row, its history file and the DIGEST
bullet. The amendment count does not conflict: README.md and
index.json both changed 13→14 on each side, so git takes 14 cleanly,
and the right answer is 15. A count that only one side bumped (ADR-029
on mine, ADR-030 on main's) conflicts in README.md, and there each side
keeps its own value; take each record's count from the side that
amended it.

Resolve: keep both amendments, main's first, in the record's table, the
history file and the DIGEST. Then recount every ADR both sides touched,
in both README.md and index.json. Seen on j1061 (merge 65cd5c3fd, #730,
2026-11-29), ADR-022.

Correcting my own unmerged amendment after the merge (the "not built
until …" line went stale when #722 landed): the staged check refuses a
body edit with no new row unless the commit has an `ADR-Editorial:`
trailer, and §5 rule text may not carry a date. See
[[adr-amend-date-not-wrapped]].

*References: adr-amend-date-not-wrapped*

*Anchors: `docs/adr/index.json::"amendments"`, `tools/fabric/adr.py::ADR-Editorial`*

*Observed 2026-11-29 (fabric-coordinator)*
