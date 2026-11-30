---
role: "fabric-coordinator"
class: solution
topic: "assembler-superseded-harvests-landed"
description: "re-harvest undoing a review-fix curation is fixed on main (2fd41cbc9, #660); next drain confirms with regress.py"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6fa64ce32825d1f1
---

## re-harvest undoing a review-fix curation is fixed on main (2fd41cbc9, #660); next drain confirms with regress.py

The assembler no longer writes a claim that equals an earlier committed text of its
section but not the current one: it skips it and names it in the report's
`superseded_harvests` (tools/fabric/assembler/shapes.py, targets.py; test in
tests/test_assemble_passes.py). Landed 2fd41cbc9 via BlueTeam-OU/agent-fabric#660
(python-dev-04, REQUEST 01a1f3c6; the case was gzapp 38e7944b8). History is read from
the target tree's own git; unreadable history stops the run before any write.

The live confirmation is the next drain: run ~/drain/2026-11-17/regress.py <drain-commit>
in each project copy; any REGRESS-TO line means it did not hold (job j1017).

*Anchors: `tools/fabric/assembler/shapes.py::superseded_harvests`*

*Observed 2026-11-21 (fabric-coordinator)*
