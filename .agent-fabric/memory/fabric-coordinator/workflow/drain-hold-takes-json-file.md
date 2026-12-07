---
role: "fabric-coordinator"
class: workflow
topic: "drain-hold-takes-json-file"
description: "Holding a slice back in a project drain half — assemble.py --hold takes a FILE (JSON list of \"<role>/<class>:<topic>\"), not a key; the hold lasts one run"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapi.brand
    working_copy: gzapi.brand
derived_from:
  - 445728173e402c88
---

## Holding a slice back in a project drain half — assemble.py --hold takes a FILE (JSON list of "<role>/<class>:<topic>"), not a key; the hold lasts one run

`tools/fabric/assemble.py --hold` takes a path to a JSON list of keys
(`["brand-comms/rationale:gzapi-site-location-kutaisi-only"]`); a bare
key is refused as "cannot be read" (assembler/intake.py hold_back). The
held claim's watermark stays just short of it, so the next drain
harvests it again and lands it unless that run passes --hold again —
the hold is not carried forward. Used on gzapi.brand#16 (b8f82c4,
2026-12-04) for a rationale slice that contradicted accepted record
0003; precedent 4da33ce. A rationale slice that disagrees with an active
record is held, and its author asked (REQUEST) to amend the record or
correct the memory. See [[drain-hold-dangles-links]].

*References: drain-hold-dangles-links*

*Anchors: `agent-fabric:tools/fabric/assembler/intake.py::def hold_back`*

*Observed 2026-12-04 (fabric-coordinator)*
