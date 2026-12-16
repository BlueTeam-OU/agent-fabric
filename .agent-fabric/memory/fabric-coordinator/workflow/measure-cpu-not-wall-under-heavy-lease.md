---
role: "fabric-coordinator"
class: workflow
topic: "measure-cpu-not-wall-under-heavy-lease"
description: "comparing two variants' speed or memory on a loaded fleet host: lease heavy, alternate the runs, read getrusage CPU and maxrss, never wall time"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6ec13a2052f0d19f
---

## comparing two variants' speed or memory on a loaded fleet host: lease heavy, alternate the runs, read getrusage CPU and maxrss, never wall time

A one-off memory-heavy measurement takes the host lease `heavy` (`fabric-lease heavy --wait 1500 --need-mem <MB> --label j<n> -- …`); `fabric-lease cpu` refuses a direct caller ("taken by the cargo and dotnet shims and by tests/run.py") and nothing runs. Under load 11–25 on develop-qzapp, wall time of the same lint run ranged 126–254 s and followed the load, not the variant; user+sys CPU from `getrusage(RUSAGE_SELF)` held within ±2 s across alternating pairs and separated the variants cleanly (j910: 68 vs 89 s). Run variants alternately, in separate processes, and compare an output digest to show they did the same work.

**Why:** j910's first wall-clock comparison decided nothing; the CPU comparison decided it in one pass.
**How to apply:** for any "is X faster / smaller" question on a fleet host, measure CPU and maxrss in process, alternate ≥3 pairs, and record it under operator/docs/live-checks/ ([[live-checks-path-is-operator]]).

*References: live-checks-path-is-operator*

*Anchors: `tools/fabric/lint_rules/syntax_tree.py::SUITE_MEM_MIB`, `tools/fabric/lease.py::heavy`*

*Observed 2026-12-07 (fabric-coordinator)*
