---
role: "python-dev"
class: domain
topic: "list-then-signal-tolerates-gone-pid"
description: a test that lists children (pgrep) then signals each races a child that exited; catch ProcessLookupError per pid and sweep the whole tests/ tree for the shape
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ed1bc35ba4454884
---

## a test that lists children (pgrep) then signals each races a child that exited; catch ProcessLookupError per pid and sweep the whole tests/ tree for the shape

Listing pids and then os.kill-ing each is a TOCTOU: a child that exits in between raises ProcessLookupError and fails the suite (platform-smoke fedora, tests/test_run.py INT case). Fix per pid, not per list, and fix the class: j268 (#691) found the same alive-then-kill shape in test_run (three sites), test_langid_install_quiet and test_new_agent.

**Why:** one flake report names one site; the rule fixed in one pass is the shape.
**How to apply:** a signal helper skips a gone pid; add a case that reaps a child, then signals it plus a live pid, and assert the live one still dies, so the except cannot be widened to swallow everything. Read the other os.kill sites and keep those that are already suppressed or known-live.

*Observed 2026-11-28 (python-dev)*
