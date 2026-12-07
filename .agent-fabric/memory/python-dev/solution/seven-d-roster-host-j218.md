---
role: "python-dev"
class: solution
topic: "seven-d-roster-host-j218"
description: "j218 #783 — 7d writes roster-row host from the worker's own hostname -s; fixture and arming traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f3f17b29bcab1c0b
---

## j218 #783 — 7d writes roster-row host from the worker's own hostname -s; fixture and arming traps

#783 (merged 2026-12-04): `carrier_step.placement_host` adds `host` (registry id from `host_steps.host_check`, i.e. `hostname -s`) to the row 7d writes, none on the registry's one ssh-null host; unreadable registry or unknown host = failed step. Imports of `host_steps` and the roster library are lazy inside the function, since new_agent.py imports carrier_step on every run.
**Why/traps:** test_new_agent_cli's fixture fab tree needed `tools/fabric/gzcoord` copied (worker reads roster there); `git checkout -- file` during a mutation loop reverts an uncommitted source edit too (stage first); a below-minimum PR on a security-boundary path arms only on a REPLY with the `AUTHORIZES: <repo>#<n>@<head>` header line (a plain mention is refused), then `fabric-pr arm --authorization <id> --defer "<head8>:F<n>" "<why>"`; the coordinator reads the head first (queued as its own job, hours). A P3 found after the posted review: carry it with --defer rather than push (a push voids their read). F4 (malformed-registry tests) is job j222.

*Anchors: `tools/fabric/provisioning/carrier_step.py::placement_host`*

*Observed 2026-12-04 (python-dev)*
