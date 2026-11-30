---
role: "python-dev"
class: workflow
topic: "j276-already-fixed-check-main-first"
description: "a request's defect may already be fixed on main by the requester's own commit; check origin/main and the test before building"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 671b06e4ab5c7e32
---

## a request's defect may already be fixed on main by the requester's own commit; check origin/main and the test before building

j276 (show_page acks before stdout flush): origin/main already held the flush (9f331ecaf) and the closed-pipe test in tests/test_gzcoord_carrier_adapters.py when the session started. Proof it was live: replace `sys.stdout.flush()` with `pass`, that test FAILs; restore by cp, tree clean. Closed with REPLY + `fabric-jobs done --no-artifact "<why>" <id>`.

**Why:** the requester commits under the shared git author, so a fix can land between the request and the pickup.
**How to apply:** `git fetch`, `git log -S<symbol> origin/main -- <file>` and grep the tests before planning; then reply instead of re-implementing. `done --no-artifact` takes the reason as its argument.

*Observed 2026-11-28 (python-dev)*
