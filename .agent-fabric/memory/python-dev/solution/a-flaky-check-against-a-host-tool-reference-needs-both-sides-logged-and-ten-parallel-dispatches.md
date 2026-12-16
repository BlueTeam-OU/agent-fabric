---
role: "python-dev"
class: solution
topic: "a-flaky-check-against-a-host-tool-reference-needs-both-sides-logged-and-ten-parallel-dispatches"
description: "A 10 percent stripped-nightly flake was the test's own reference (date +%s%3N misreading a fraction starting with zero), not the code: log both sides of a host-tool comparison and dispatch about ten nightlies in parallel to reproduce."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bc4e15b8532def96
---

## A 10 percent stripped-nightly flake was the test's own reference (date +%s%3N misreading a fraction starting with zero), not the code: log both sides of a host-tool comparison and dispatch about ten nightlies in parallel to reproduce.

- Read subsecond digits as text (`stamp_ms` takes the first three fraction digits); `date -d` on older coreutils read `.005186207` as 518.
- `stripped_run.failing_lines` keeps a failing check's detail lines: put both compared values in the detail.
- Reproduce: dispatch ~10 `workflow_dispatch` runs in parallel (concurrency group is per run).
- A surviving mutant may be a sample text containing the keyword the code matches (e.g. "FAIL" in a detail line).

*Anchors: `tests/test_store_enroll_cli.py::stamp_ms`, `tests/stripped_run.py::failing_lines`*

*Observed 2026-12-13 (python-dev)*
