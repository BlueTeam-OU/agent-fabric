---
role: "fabric-coordinator"
class: solution
topic: "section-writers-stale-keys-gone-12-14"
description: "section_writers keys in drain reports are rekeyed to operator/ since the step-D move; read a key acceptance on the unpushed local reports, with the old report re-measured by the same script as the control"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 94602c198a6e6e2d
---

## section_writers keys in drain reports are rekeyed to operator/ since the step-D move; read a key acceptance on the unpushed local reports, with the old report re-measured by the same script as the control

The section_writers stale-key defect (#821, merged b2d06b28d) is fixed in the drain's output. On 2026-12-15 every last-drain-report.json of the 2026-12-14 drain (17 project halves, local in ~/drain-wc/2026-12-14 and the j259 worktree, fabric half acd680921 not yet pushed) had 0 keys under memory/domains/, 0 bare memory/ keys and 0 operator/ keys duplicated by their stripped form. All 379 operator/ keys in the fabric half resolve in blueteam-fabric. The same script, run on old reports as a control, still finds the old defect: 342 keys at 76a9d3c43 and 3+3 in blueteam.ee d1d81874f (12-07).

**Why:** j156 (F2) and j168 (rekey half) name this same defect. Those halves are done. j156's INDEX-link half and j168's retired_copies and correction-sibling halves were not checked.

**How to apply:** when j156 or j168 comes up, drop only the parts not yet checked. If j259 re-runs the assembly before it pushes, run the check again on the new reports. Related: [[drain-report-stale-writer-keys]].

*References: drain-report-stale-writer-keys*

*Anchors: `tools/fabric/assembler/slices.py::section_writers`*

*Observed 2026-12-15 (fabric-coordinator)*
