---
role: "python-dev"
class: solution
topic: "a-budget-handed-to-a-fan-out-is-the-time-left"
description: "A budget handed to each element of a fan-out is the time left (deadline - now), not the whole budget; clamp before multiplying; a stub with an old signature hides a dead thread"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b66c4063ee18e324
---

## A budget handed to each element of a fan-out is the time left (deadline - now), not the whole budget; clamp before multiplying; a stub with an old signature hides a dead thread

Every control-link send line carries an int `wait_ms` (reply 10000, request min(wait_s, ttl_s) less hold).
- **A budget handed to each element of a fan-out is the time LEFT** (`deadline - now`), not the whole budget: the child holds a late send past the deadline/ttl_s (round 1 P2).
- **A stub with the old signature hid a dead thread**: a 2-arg `child.send` lambda raised TypeError inside the carrier thread and the test stayed green. After a signature change grep every `.send = lambda`/patch of it, and grep the log for "Exception in thread".
- **Clamp before multiplying**: `1e306*1000` is inf and `round(inf)` raises; `round` not `int` keeps 9999.99 at 10000, pinned by a direct unit assertion.
- 0 work commits (an `Answers:` trailer counts fixes) arms only with the coordinator's header `AUTHORIZES: owner/repo#N@sha`; a new commit moves the head and needs a new word.
- Review loop: save round N before `next`; the next request is the previous round's `-rrN.json`; post-review is bare.
- `grep '^exit '` matches test lines; wait for the wrapper's own exit line.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::def wait_ms`, `tools/fabric/gzcoord/carrier/control_link.py::def send_to`*

*Observed 2026-12-13 (python-dev)*
