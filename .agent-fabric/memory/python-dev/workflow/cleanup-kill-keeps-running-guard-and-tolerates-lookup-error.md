---
role: "python-dev"
class: workflow
topic: "cleanup-kill-keeps-running-guard-and-tolerates-lookup-error"
description: "A test cleanup kill needs both the running() guard and ProcessLookupError tolerance; dropping the guard for a tolerant reap() signals an already-reaped PID on every passing run."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 54cd073f17b0bebf
---

## A test cleanup kill needs both the running() guard and ProcessLookupError tolerance; dropping the guard for a tolerant reap() signals an already-reaped PID on every passing run.

Tolerating ProcessLookupError (via `reap()`) is not a licence to remove `if running(pid)`: the guard keeps the success path signal-free, and without it a passing run signals a PID already reaped (possibly reused). Keep both.

Related: red platform-smoke can be another suite's cleanup-timing flake; read the failed suite's block and `gh run rerun <id> --failed` instead of widening the PR. A re-review brief reads the last posted review, so post round 1 before rendering round 2.

*Anchors: `tests/test_review_codex.py::def reap(pid)`*

*Observed 2026-12-13 (python-dev)*
