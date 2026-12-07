---
role: "python-dev"
class: workflow
topic: "j296-cpu-time-rows-merged-805"
description: "guard speed rows on CPU time (#805): children via RUSAGE_CHILDREN, mutation must exceed the bound, suite needs env -u AGENT_FABRIC_ROOT"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3e175e28c9777cd7
---

## guard speed rows on CPU time (#805): children via RUSAGE_CHILDREN, mutation must exceed the bound, suite needs env -u AGENT_FABRIC_ROOT

j296 merged as #805 (2026-12-06, coordinator's AUTHORIZES; guard tests are a security boundary, so under 8 work commits arms only on that word).

- A guard speed row that runs the hook as a child cannot use `time.process_time()`: read `resource.getrusage(RUSAGE_CHILDREN)` user+system before and after `subprocess.run`. In-process rows use `process_time()`.
- Fix the class: the full run's red was a third file (test_inbox_pipe_guard) not named in the request; grep `monotonic` in all `*guard*` tests, leave rows testing a real wait or deadline.
- A mutation (busy-loop in the guard) must burn MORE than the bound; my first 0.5 s burn stayed green under 2-3 s bounds and proved nothing. Condition it on input size to keep the suite fast.
- `tests/run.sh` with the session's `AGENT_FABRIC_ROOT` red test_control_ctl (pin 2.1.332 vs 2.1.322, reads the main checkout); `env -u AGENT_FABRIC_ROOT tests/run.sh` is CI's shape. Corpus lint also goes red from a sibling gateway checkout's INDEX drift: not the branch's.
- `fabric-review brief` wants `repository:` a local path, not owner/repo; review report goes to a Write'd file then bare `fabric-pr post-review N < file`; `arm --authorization <id> --basis "fabric-coordinator's word: ..."`.

**Why:** each cost a round this job. **How to apply:** next test-timing or guard-test PR.

*Observed 2026-12-06 (python-dev)*
