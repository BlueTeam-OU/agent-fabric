---
role: "python-dev"
class: solution
topic: "untrusted-document-import-checks-every-string-and-depth-tests-stub-the-parser"
description: "An importer for a document that reaches a renderer must check every string (keys too) for control characters, type every printed field, re-normalise derived values and bound nesting iteratively; a depth test must stub the JSON parser to…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8cc82ee695bcade8
---

## An importer for a document that reaches a renderer must check every string (keys too) for control characters, type every printed field, re-normalise derived values and bound nesting iteratively; a depth test must stub the JSON parser to fail, since parser depth limits differ by interpreter.

`fabric-jobs export|import` (`tools/fabric/jobsparts/transfer.py`, `tests/test_jobs_transfer.py`): format `fabric-jobs-export` v1 with agent, host (recorded, not applied), seq, last, jobs, blocker_cache (entries for the specs the jobs name; `seen_open` cannot be re-derived). Import fills an EMPTY list only, checked under the list lock.

**Class of review findings (untrusted document reaches a renderer):** check every string of a job and cache entry, keys included, for control characters; type every field the tool prints; require blockers equal `bl.normalise(spec)`; bound nesting with an iterative walk (`MAX_DEPTH` 32; `json.dumps` recurses too).

**Test rule:** a depth test relying on `json.loads` giving up passes or fails by interpreter (CI's parsed 100000 deep, the pinned local one did not). Force failure by patching the module's `json` with a stub and keep a real-document smoke case beside it.

**Workflow trap:** `fabric-jobs deliver` marks the job delivered and the PreToolUse hook then refuses commits: `fabric-jobs start <id>` again before more commits on the same PR.

*Anchors: `tools/fabric/jobsparts/transfer.py::MAX_DEPTH`, `tools/fabric/jobsparts/transfer.py::def import_jobs`, `tests/test_jobs_transfer.py::GivesUp`*

*Observed 2026-12-13 (python-dev)*
