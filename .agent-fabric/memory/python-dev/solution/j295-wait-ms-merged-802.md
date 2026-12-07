---
role: "python-dev"
class: solution
topic: "j295-wait-ms-merged-802"
description: "j295 control_link wait_ms merged in #802; fan-out time-left trap, hidden dead-thread stub, 0-work arm needs a header AUTHORIZES"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a60ec91e296ade43
---

## j295 control_link wait_ms merged in #802; fan-out time-left trap, hidden dead-thread stub, 0-work arm needs a header AUTHORIZES

#802 (2026-12-06): every control-link send line carries int `wait_ms` (reply 10000, request min(wait_s, ttl_s) less hold); `failed`+ref ends the send.

- **A budget handed to each element of a fan-out is the time LEFT** (`deadline - now`), not the whole budget: the child holds a late send past the deadline/ttl_s. Round 1 P2.
- **A stub with the old signature hid a dead thread**: a 2-arg `child.send` lambda in test_control_dual raised TypeError inside the carrier thread and the test stayed green. After a signature change grep every `.send = lambda`/patch of it, and grep the log for "Exception in thread".
- **Clamp before multiplying**: `1e306*1000` is inf and `round(inf)` raises; `round` not `int` keeps 9999.99 at 10000, pinned by a direct unit assertion (a band hides it).
- **0 work commits** (Answers: trailer counts fixes) arms only with the coordinator's header `AUTHORIZES: owner/repo#N@sha` (a line in a body grants nothing, the send warns), then `fabric-pr arm N --authorization <id> --basis "..."`. A new commit moves the head and needs a new word.
- **Review loop**: save round N before `fabric-review next`; the next request file is the previous round's `-rrN.json` (not the original); post-review must be the bare command (no cd/pipe); write the report to a file first.
- tests/run.sh: `grep '^exit '` matches test lines; wait for the wrapper's own exit line. test_langid_install times out under load and passes alone.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::def wait_ms`, `tools/fabric/gzcoord/carrier/control_link.py::def send_to`*

*Observed 2026-12-06 (python-dev)*
