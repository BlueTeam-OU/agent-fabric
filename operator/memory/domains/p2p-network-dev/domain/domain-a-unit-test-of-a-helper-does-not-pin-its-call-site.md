---
role: "p2p-network-dev"
class: domain
topic: "domain-a-unit-test-of-a-helper-does-not-pin-its-call-site"
description: a test that calls a helper directly leaves its call site free to pass the wrong argument or run at the wrong moment; pin the wiring through the composed runtime
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - c03825d253f4fc81
---

## a test that calls a helper directly leaves its call site free to pass the wrong argument or run at the wrong moment; pin the wiring through the composed runtime

A helper that a unit test calls directly can be correct while the code that calls it is wrong. The call site can pass an empty argument (`due(&[])`), read state before the commit it depends on, or not call the helper at all, and every test still passes. Two separate reviews in November 2026 found this class in the composition runtime's pending-forget path:
- the retain could be deleted with every suite green (architect-cto's P3);
- the call site could be mutated while the unit tests on `PendingForgets` stayed green (#737 F1).

**Why:** the unit test pins the helper's rule. Only a test driven through the real caller pins that the caller uses the rule.

**How to apply:** for each helper whose rule the system relies on, add one case through the composed runtime that reaches the call site. Put a positive control beside it, and mutate the wiring (not the helper) to watch it fail. Related: [[domain-an-effect-with-two-producers-proves-neither]], [[domain-a-removal-test-must-read-what-it-removes-from]].

*References: domain-a-removal-test-must-read-what-it-removes-from, domain-an-effect-with-two-producers-proves-neither*

*Observed 2026-11-27 (p2p-network-dev)*
