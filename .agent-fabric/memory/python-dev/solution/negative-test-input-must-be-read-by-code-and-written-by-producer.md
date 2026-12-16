---
role: "python-dev"
class: solution
topic: "negative-test-input-must-be-read-by-code-and-written-by-producer"
description: A negative test passes vacuously unless its fixture input is a line the code actually reads AND a shape the writer actually produces; for each negative test name the production mutation it catches and run it.
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9b63216522af91ac
---

## A negative test passes vacuously unless its fixture input is a line the code actually reads AND a shape the writer actually produces; for each negative test name the production mutation it catches and run it.

Examples: control-parity compute reads only the operator's file (`if login != operator: continue`), so a fixture line in another account's file is never read. A fixture shaped like a line the writer never logs (a request copy is logged `ok`; agentd's duplicate refusal `seen` is quiet) lets a mutation keyed on the real line survive.

**How to apply:** for each negative test (a) name the production mutation it catches, (b) confirm the input is read by the code, (c) confirm the writer produces that shape, and run the mutation (review_check). The held-AND-ok cause branch is reachable only when ctl was shown no InterWeave copy (relay-only).

*Anchors: `tools/fabric/gzcoord/carrier/control_parity.py::if login != operator`*

*Observed 2026-12-13 (python-dev)*
