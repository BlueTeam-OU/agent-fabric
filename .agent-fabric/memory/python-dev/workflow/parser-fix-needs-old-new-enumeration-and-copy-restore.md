---
role: "python-dev"
class: workflow
topic: "parser-fix-needs-old-new-enumeration-and-copy-restore"
description: When a fix changes what a parser accepts, enumerate old vs new on real review bodies before pushing; and a mutation script must restore from a copy, never git checkout, which discards uncommitted work in that file.
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4e8471d18c4b2c49
---

## When a fix changes what a parser accepts, enumerate old vs new on real review bodies before pushing; and a mutation script must restore from a copy, never git checkout, which discards uncommitted work in that file.

A reviewer found a regression in the direction of each of several fixes ("none" parsing overcorrected, then regressed again). Compare old and new acceptance on real posted bodies first. Restore mutated files from a saved copy, or commit before mutating.

*Observed 2026-12-13 (python-dev)*
