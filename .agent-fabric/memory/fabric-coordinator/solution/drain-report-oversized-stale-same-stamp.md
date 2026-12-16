---
role: "fabric-coordinator"
class: solution
topic: "drain-report-oversized-stale-same-stamp"
description: "A drain report's oversized claim count that disagrees with the slice usually comes from an earlier run of the same stamp; the merge appends instead of replacing"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0f4c9b31da9db609
  - 20cf3daa4cf3793b
---

## A drain report's oversized claim count that disagrees with the slice usually comes from an earlier run of the same stamp; the merge appends instead of replacing

merge_reports (tools/fabric/assembler/slices.py) merges a same-stamp report
by appending each REPORT_LISTS list without repeats. oversized_claims and
oversized_claim_details include the token count, so after a rerun the
earlier run's entry stays: beside the new one, or alone when the rewrite
is under budget. oversized_by_origin then asks the author to split a claim
that no longer needs it (InterWeave #829 fc1bf667, ~1884 left after a
rewrite to ~1707). Contracted 2026-12-04 to python-dev-04 together with
j184 (REQUEST 01a24250, my j34). The rule: a run that assembled a slice
replaces that slice's oversized entries.

Fixed by #787 (merged 2026-12-05, 4d47d01e0): each run records
claims_assembled (slice, memory, heading, origins), and the merge drops an
earlier run's oversized detail with the same identity. A detail without a
heading is kept, never matched by guess. Not yet confirmed on live data:
InterWeave's report was cleaned by hand (bb236594b) and the 12-04 bundle
was not kept, so only the next drain shows it (my j34, clock 2026-12-11).
Read back 2026-12-11 on interweave a28ca1cfb (12-07 drain, one run, new
stamp): 24 oversized entries, no slice twice, the en-phrases-read-two-ways
row gone; claims_assembled is stripped from the committed report by design
(slices.py merge hand-off). The rewrite-between-same-stamp-runs path did not
occur live; test_assemble covers it. j34 closed on that.
When a report is cleaned by hand, keep the bundle so a fix can be replayed.
Related: [[drain-report-stale-writer-keys]].

*References: drain-report-stale-writer-keys*

*Anchors: `tools/fabric/assembler/slices.py::claim_identity`, `tools/fabric/assembler/core.py::claims_assembled`*

*Observed 2026-12-11 (fabric-coordinator)*
