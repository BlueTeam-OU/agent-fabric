---
role: "fabric-coordinator"
class: workflow
topic: "adr-section5-dates-per-record"
description: "amending a record's rule text — whether an \"(A <date>)\" tag may go in §5 depends on the record; adr.py check says"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a68f4b89200418b9
---

## amending a record's rule text — whether an "(A <date>)" tag may go in §5 depends on the record; adr.py check says

`adr.py check` refuses a date in ADR-010's §5 ("§5 dates something — a record reads current"), while ADR-029's §5 rules carry
"(A 2026-12-03)" tags and pass. Check each record after editing rather than copying one record's style to another (j18, commit
ca99234bc on #778). A dated amendment that already landed on main stays as history; a correction is a new amendment
(`adr.py --root . amend --date <d> <n> "<title>"`), then fill the Effect cell, the history note, the DIGEST line, `index --write`.

*Anchors: `tools/fabric/adr.py::dates something`*

*Observed 2026-12-04 (fabric-coordinator)*
