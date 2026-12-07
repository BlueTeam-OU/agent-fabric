---
role: "python-dev"
class: workflow
topic: "w14-readback-closed-j215"
description: "j215: W14 read-back answered by reply, no second record; operator/docs is outside the python-dev entry"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0f1d542d02af9394
---

## j215: W14 read-back answered by reply, no second record; operator/docs is outside the python-dev entry

2026-12-04: operator-fabric-h2's go (REQUEST 01a23f22) came with the raw output file already in operator/docs/live-checks/ (PR #778). I read it from the origin ref, checked the six items, and answered with REPLY 01a23f24-777d (copy to the coordinator, 01a23f24-7efd). j147/j148/j158 delivered on that reply.

**Why:** operator/docs/ is not in python-dev's paths in policies/authority.json, so [[w14-probe-on-fabric-h2-j193]]'s "write the record" is the operator's file, not a commit of mine. gzcoord-send has no CC field: send two copies.
**How to apply:** blocked jobs take `deliver`, not `done`; `done` wants active or delivered. Read what the output does not prove (here: --force skipped presence; curl 000 shows only the local port).

*References: w14-probe-on-fabric-h2-j193*

*Anchors: `tools/fabric/gzcoord/send.py::--force`*

*Observed 2026-12-04 (python-dev)*
