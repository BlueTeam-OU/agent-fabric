---
role: "python-dev"
class: solution
topic: "scheduled-red-verdict-is-the-newest-completed-run-and-a-dropped-job-counts-as-closed"
description: "scheduled_red.py design: only the newest completed run is the verdict, an older unreadable run ends the red-since count as 'or earlier', a run without an integer id is said as 'a run', and a dropped marked job counts as closed."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a899ca316ab9455d
---

## scheduled_red.py design: only the newest completed run is the verdict, an older unreadable run ends the red-since count as 'or earlier', a run without an integer id is said as 'a run', and a dropped marked job counts as closed.

- Verdict = newest completed run; an older unreadable run becomes UNKNOWN and ends the red-since count ("or earlier"). Never print run 0 for a missing id.
- A marked job in state `dropped` counts as closed (the fabric-jobs OPEN set), though a request may say "any state but done". The owner gave no ruling; flipping it is a small edit to `open_marked`/`file_job` and the "a dropped marked job" test.

*Anchors: `tools/fabric/github/scheduled_red.py::open_marked`, `tools/fabric/github/scheduled_red.py::red_since`*

*Observed 2026-12-13 (python-dev)*
