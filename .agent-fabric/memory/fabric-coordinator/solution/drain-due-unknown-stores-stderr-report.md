---
role: "fabric-coordinator"
class: solution
topic: "drain-due-unknown-stores-stderr-report"
description: "fabric-drain-due's 'N unknown, no usable harvest report' = stores whose harvester warned: the op parses all of stderr as JSON; the claim count misses them"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 986b7c01deff3abc
---

## fabric-drain-due's 'N unknown, no usable harvest report' = stores whose harvester warned: the op parses all of stderr as JSON; the claim count misses them

2026-11-17, j689: the 2026-11-16 drain-due report said "347 claims in 47 stores, 77 unknown". Of the
unknown stores, 37 were "no usable harvest report". Those 37 were exactly the bundles whose
harvest-report.json had anchor_warnings, applied_corrections_skipped or superseded_originals; the 57
"ok" stores had none of the three. harvest_memory.py prints one `harvest_memory: …` line per entry on
stderr before the JSON report, and `control/ops/memory.py` `_report()` loads all of stderr as JSON,
so the row's report is null. The count therefore missed the biggest stores (mine: 161 drainable).
Against the origin watermarks, the real backlog was about 959 claims in 75 bundles, not 347.
The other 40 unknown stores, "bundle no-working-copy", are stores of job copies that have gone, as expected.

Fix contracted to python-dev-01 (REQUEST 01a1e8f9-b12c-75d4-b0fa-8e662129e3c3, its j254, on #638).
Until it lands, read a drain-due job through `~/drain/2026-11-09/real_backlog.py <kit>`. It now splits
on "\n": `str.splitlines()` also breaks a JSONL line at U+2028 and similar separators, and so one bundle
looked corrupt when it was not.
Related: [[drain-age-bound-counts-whole-store]], [[drain-procedures]].

*References: drain-age-bound-counts-whole-store, drain-procedures*

*Anchors: `tools/fabric/control/ops/memory.py::_report`, `tools/fabric/harvest_memory.py::harvest_memory: warning`*

*Observed 2026-11-17 (fabric-coordinator)*
