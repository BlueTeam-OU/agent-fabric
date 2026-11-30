---
role: "fabric-coordinator"
class: solution
topic: "request-close-no-artifact-unfences"
description: "closing a REQUEST job --no-artifact no longer fences the session's own commit; one with an artifact still does"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9c73d95c72a5419e
---

## closing a REQUEST job --no-artifact no longer fences the session's own commit; one with an artifact still does

Since #687 (j178 by python-dev-02, ADR-037 rule 3 amended, merged 2026-11-22), a request job moved to done with `--no-artifact` and no stored artifact gets its session ids flagged `unfenced` (tools/fabric/work/lifecycle.py), so the job-copy guard lets the session commit its own job afterwards. It closed the deadlock in j1024, where the owner had to hand-commit auto-mode.json for #674.

Still fenced: a request closed WITH an artifact (named, or stored by deliver). The job record cannot tell whether that artifact is another agent's, so a session that closes a request against someone else's PR stays marked. Close such requests `--no-artifact "<PR ref>"` when you are not the author, or work them in a fresh session.

Test: tests/test_jobs_request_unworked.py (runs alone with fabric-python, no pytest).

*Anchors: `tools/fabric/work/lifecycle.py::unfenced`, `tests/test_jobs_request_unworked.py::unfenced`*

*Observed 2026-11-22 (fabric-coordinator)*
