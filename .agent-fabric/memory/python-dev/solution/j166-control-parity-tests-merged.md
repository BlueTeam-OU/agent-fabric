---
role: "python-dev"
class: solution
topic: "j166-control-parity-tests-merged"
description: "j166 #664 merged 44c94005; held-then-ok test, seen line moved to operator file; open P3 on seen fixture shape"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dde310588e58bb20
---

## j166 #664 merged 44c94005; held-then-ok test, seen line moved to operator file; open P3 on seen fixture shape

#664 merged 2026-11-18 (1 work, 0 fix); test-only, control_parity.py unchanged.

- compute reads only the operator's file (`if login != operator: continue`), so a fixture line in another account's file is vacuous; put it in the operator's rows.
- The cause branch with held AND ok is reachable only when ctl was shown no InterWeave copy (relay-only outcome).
- Open P3: the `seen` fixture is a shape the writer never logs (a request copy is logged verdict `ok`; agentd's duplicate refusal `seen` is QUIET). A mutation keyed on an agentd request/ok line survives. Fix: request to `[OP]` with the operator's agentd `ok` line as written.

**Why:** a test whose input is never read passes under every mutation; the review proved it by running mutations through review_check.
**How to apply:** for each negative test, name the production mutation it catches and check the input line is one the code reads AND one the writer produces. `fabric-review brief` takes the request file directly and lens names are fixed (no test-validity; use general).

*Anchors: `tools/fabric/gzcoord/carrier/control_parity.py::if login != operator`*

*Observed 2026-11-18 (python-dev)*
