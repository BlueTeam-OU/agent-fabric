---
role: "fabric-coordinator"
class: rationale
topic: "new-agent-sudo-batching-663"
description: "why new_agent.py still makes ~41 sudo calls per account, and what was decided against batching more (j915/j168, #663)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 69482bbc43bfa444
---

## why new_agent.py still makes ~41 sudo calls per account, and what was decided against batching more (j915/j168, #663)

new_agent.py's privileged calls were measured by python-dev-03 (j168, REPLY 01a1eff2) at 50 sudo calls per account, 18 of them login shells (`env -i bash -lc true` is 29 execs vs 1 for `bash -c`). The 4050 execs j830 saw in test_new_agent_cli came from the fixture's fake sudo/env chain (it rewrites -lc to -c), not from production.

Decided 2026-11-18 (REQUEST 01a1eff3/01a1eff4): build item 1 (step 4's git calls and step 10's read-backs each one login shell as the account) and item 2 (path probes as one `fabric-python -I` call as the account, not root). Declined item 3 (one root helper for useradd..chown: widens the root surface for ~6 execs) and item 4 (one root batch: network fetches would run as root). Landed as #663 (merged 2026-11-18): 50 -> 41 sudo calls, 18 -> 12 login shells in the fixture. A probe error now stops the run (accepted, REQUEST 01a1f04e). Fixture -lc downgrade and the root -S bus probe: declined as jobs. Record pending: j981 (ADR-010 amendment); real-host read-back: j982 at j924's first run.

**Why:** the remaining sudo calls are root account setup and the account's own installers; fewer would need new root code.
**How to apply:** someone proposing "batch new_agent's sudo" again gets this, not a new measurement. Related: [[bash-to-python-wave-9]].

*References: bash-to-python-wave-9*

*Observed 2026-11-19 (fabric-coordinator)*
