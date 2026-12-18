---
role: "fabric-coordinator"
class: rationale
topic: "new-agent-sudo-batching-663"
description: "why new_agent.py still makes ~41 sudo calls per account, and what was decided against batching more (j915/j168, #663)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2e104c0198b49b19
  - 69482bbc43bfa444
---

## why new_agent.py still makes ~41 sudo calls per account, and what was decided against batching more (j915/j168, #663)

python-dev-03 measured new_agent.py at 50 sudo calls per account, 18 of them login shells (j168, REPLY 01a1eff2). The 4050 execs j830 saw came from the fixture's fake sudo/env chain, not production.

Decided 2026-11-18 (REQUEST 01a1eff3/01a1eff4): items 1 and 2 built in #663 (step 4 and step 10 each one login shell as the account; path probes one `fabric-python -I` call as the account, not root). Item 3 (one root helper useradd..chown, ~6 execs) and item 4 (one root batch: network fetches as root) declined. A probe error stops the run (REQUEST 01a1f04e). The root `test -S` bus probe in carrier_step.py and the fixture's -lc downgrade stayed as they were.

The record is now ADR-010 §5 rule 6 (probe errors, the bus probe named as the exception) and rule 17 (batching only inside the account's own shell), amendment 2026-12-12, commit 5d88e330 on #871 (j73, was j981). The real-host read-back is still j982.

**Why:** fewer sudo calls would need new root code, which widens the root surface.
**How to apply:** a proposal to batch new_agent's sudo again is answered by ADR-010 rule 17, not a new measurement.

*Observed 2026-12-11 (fabric-coordinator)*
