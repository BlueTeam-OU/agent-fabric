---
role: "python-dev"
class: solution
topic: "fresh-job-refuses-active-and-no-memory-waiver-j194"
description: "j194 #809 — fabric-fresh --job refuses while another job is active (guard reads the active job as the session's); switch --no-memory waiver; review traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c4f7d25a5175d433
---

## j194 #809 — fabric-fresh --job refuses while another job is active (guard reads the active job as the session's); switch --no-memory waiver; review traps

A fresh session's `start X` is refused while another job is active, and the job-copy guard reads the active job as the session's own; so the fix is in fabric-fresh (refuse `--job X` when another job is active, unknown list = refuse), not in the guard. `switch --no-memory "<why>"` lifts only the "memory directory has not changed" refusal (UNCHANGED prefix in settle.py); a waiver of ADR-037 rule 10 step 1 needs a coordinator-written amendment, which the reviewer flagged as P2.

**Why:** j194, PR #809 (2026-12-07). A test review found the non-list-JSON job list read as "none active" — fixed.
**How to apply:** when a check reads a list from a child, require the type, not only valid JSON; test the Unknown path in-process by patching subprocess.run. test_jobs_switch takes ~8 min.

*Observed 2026-12-07 (python-dev)*
