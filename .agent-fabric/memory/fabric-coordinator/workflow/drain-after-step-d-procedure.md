---
role: "fabric-coordinator"
class: workflow
topic: "drain-after-step-d-procedure"
description: "Running a fleet drain after ADR-045 step D: operator clone as --operator, lint with AGENT_FABRIC_OPERATOR(+_GIT/_REF), blueteam-fabric half lands before agent-fabric's, retry short harvests per account"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7eda5012badbc67a
---

## Running a fleet drain after ADR-045 step D: operator clone as --operator, lint with AGENT_FABRIC_OPERATOR(+_GIT/_REF), blueteam-fabric half lands before agent-fabric's, retry short harvests per account

The first two-repository drain (2026-12-14, j259) needed five things the 12-07 procedure did not say:

1. **Harvest parts go missing on the fleet-wide run.** `fabric-ctl all memory` left 6 of 31 accounts' bundles
   `incomplete` or "no answer" (parts never reached fabric-h2; not late). Re-run `fabric-ctl <login> memory
   --timeout 900` one account at a time: every retry was complete. Read every row's bundle status, never the exit code.
2. **Assemble with `--operator <drain clone of blueteam-fabric>`** and name every registered project's checkout with
   `--working-copy`, including an empty clone for an empty repository (blueteam.legal), or every run refuses on a
   missing hygiene list. `~/projects/agent-fabric` and `~/projects/blueteam-fabric` stay unwritten (read back).
3. **Lint takes the operator from the environment**: `AGENT_FABRIC_OPERATOR=<clone>`, plus `AGENT_FABRIC_OPERATOR_GIT=<clone>`
   and `_REF=HEAD`, or the arm.json history check reports "cannot be compared" against the login's clone.
4. **A repository with no taxonomy admits every role.** Settings repos had none, so fabric-coordinator claims landed
   there instead of re-homing; the j104 taxonomy had to be put in the clone before assembling.
5. **The blueteam-fabric half merges first**: agent-fabric's suite (test_project_import --like, test_roots_readers
   operator-copy lint) reads the login's blueteam-fabric clone, and the new indexes link domain slices only that half
   adds. Also re-measure tests/fixtures/memory-expected-hits.json when new relevant slices push a listed one down.

Report keys spelled `operator/memory/domains/...` are intended (assembler/core.py OPERATOR_KEY_PREFIX, resolved by
report_places), not a stale path.

*Anchors: `tools/fabric/assembler/core.py::OPERATOR_KEY_PREFIX`, `tools/fabric/control/ctl.py::write_bundles`, `tests/fixtures/memory-expected-hits.json::within`*

*Observed 2026-12-14 (fabric-coordinator)*
