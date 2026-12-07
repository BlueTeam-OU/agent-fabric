---
role: "fabric-coordinator"
class: workflow
topic: "cpu-lease-refuses-single-test"
description: "rerunning one load-red test file: run it bare, `fabric-lease cpu -- python3 tests/x.py` exits 2 without running it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 704fd160af91a570
---

## rerunning one load-red test file: run it bare, `fabric-lease cpu -- python3 tests/x.py` exits 2 without running it

`fabric-lease cpu -- python3 tests/<file>.py` refuses with exit 2 ("cpu is taken by the cargo and dotnet shims and by tests/run.py") and runs nothing; a loop over several files then reports every one as exit=2, which reads like a failure. Rerun a single load-blamed test file bare (`AGENT_FABRIC_ROOT=$PWD python3 tests/<file>.py`), in the background.

**Why:** j697, 2026-12-04: four load-only reds (test_new_agent, test_inbox_pipe_guard, test_post_review_shape_guard, test_shim at load 44) looked still red until the log showed the lease usage line; bare, all four passed.

**How to apply:** read the first line of a rerun's log before calling an exit 2 a test failure. See [[load-timeout-control-on-main]], [[cpu-lease-counts-runs-and-threads]].

*References: cpu-lease-counts-runs-and-threads, load-timeout-control-on-main*

*Anchors: `bin/fabric-lease`*

*Observed 2026-12-04 (fabric-coordinator)*
