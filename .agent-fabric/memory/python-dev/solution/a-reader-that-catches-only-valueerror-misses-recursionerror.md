---
role: "python-dev"
class: solution
topic: "a-reader-that-catches-only-valueerror-misses-recursionerror"
description: "A JSON reader catching only ValueError lets a deeply nested file raise RecursionError; the status section wraps it as unknown; grep the exit line, not '^exit '"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2016a828feeacabc
---

## A JSON reader catching only ValueError lets a deeply nested file raise RecursionError; the status section wraps it as unknown; grep the exit line, not '^exit '

A `status` section for a fleet hold (cell `HELD: ...` / `hold ?`): the identity reader `read_hold` catches only ValueError, so a hold.json nested past the stack raises RecursionError (not SystemExit); the section wraps it as unknown (review F1). The sibling view already had a blanket except for the same hole.
- A 1-work-commit PR on the security boundary arms only on the owner's typed word. A coordinator reply "queued, not a yes" is not the word.
- A new status section is an ADR amendment owed by the coordinator.
- A local full run had 6 reds (secrets-key reads, hook guards, shim, maintenance lock) while CI was green; `^exit ` grep matches the "exit codes" heading: wait on the real exit line.
- Post round 1 before pushing fixes; `fabric-review save N 1` then `next req.yaml --pr N` writes `req-rr2.json`; `brief` on that renders the re-review.

*Anchors: `tools/fabric/control/fleet_hold.py::section`*

*Observed 2026-12-13 (python-dev)*
