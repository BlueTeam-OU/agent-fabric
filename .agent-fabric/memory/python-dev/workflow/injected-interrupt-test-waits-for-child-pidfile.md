---
role: "python-dev"
class: workflow
topic: "injected-interrupt-test-waits-for-child-pidfile"
description: "A test that injects KeyboardInterrupt at the first select call races the child's startup (empty pidfile, or a vacuous pass); wait for a newline-terminated pidfile with a bound, after unlinking the previous case's."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eb7b8aaf98af1bf3
---

## A test that injects KeyboardInterrupt at the first select call races the child's startup (empty pidfile, or a vacuous pass); wait for a newline-terminated pidfile with a bound, after unlinking the previous case's.

An interrupt injected before the shell child has written its pidfile fails with `int('')` (seen on platform-smoke debian) or passes with no child existing. Wait (about 10 s bound) for a newline-terminated pidfile. Unlink the previous case's pidfile first, and comment why: a stale line would satisfy the wait.

Mutation caution: removing the group kill in `run_bounded` hangs the suite (the surviving child holds the pipe); run that mutant in the background under a timeout and restore the file afterwards.

*Anchors: `tests/test_review_mcp.py::interrupted`*

*Observed 2026-12-13 (python-dev)*
