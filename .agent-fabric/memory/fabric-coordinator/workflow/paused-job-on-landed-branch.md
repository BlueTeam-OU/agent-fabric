---
role: "fabric-coordinator"
class: workflow
topic: "paused-job-on-landed-branch"
description: "switch refuses when a paused job records a branch a PR landed without its work, and --repoint needs an open PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9cd35df5cc2e8c9f
---

## switch refuses when a paused job records a branch a PR landed without its work, and --repoint needs an open PR

2026-12-12, after #869 (j69) merged: j70 was paused on j69's branch before any j70 work, so its branch record pointed at the landed branch. `fabric-jobs switch` refused ("close j70 … or switch to another job by its id"), and `--repoint` is refused with no open PR. No command clears a job's branch. I dropped j70 and re-added its title as a new job (source self, so no requester is told).

**Why:** a job paused on another job's branch inherits that branch record.
**How to apply:** don't pause a not-yet-started job on a branch whose PR is about to land. If it happens anyway, drop the job and re-add it, or ask python-dev for a `--clear-branch` (not yet asked).

*Anchors: `tools/fabric/jobsparts/branching.py::which a pull request has landed`*

*Observed 2026-12-11 (fabric-coordinator)*
