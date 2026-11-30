---
role: "fabric-coordinator"
class: solution
topic: "signal-handler-event-set-reentrancy"
description: a Python signal handler guarded by Event.is_set() deadlocks when a second signal nests inside its Event.set()
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6afc9749ea0f64b8
---

## a Python signal handler guarded by Event.is_set() deadlocks when a second signal nests inside its Event.set()

A signal handler that guards itself with `threading.Event.is_set()` and then calls `set()` can deadlock. A second signal
whose handler runs nested inside `set()` sees the flag still false, because `set()` holds its non-reentrant `_cond` lock
before it sets the flag. That handler calls `set()` again, and the main thread hangs. Any thread in `wait()` hangs too,
even one with a timeout, because it blocks on acquiring the lock before the timeout starts.

This happened in `tests/run_python_suites.py` `on_stop`: a group INT, then run.py's TERM. The runner hung until run.py
KILLed it 10 s later, and the suites' output was lost (CI run 44108957646; earlier 43417991778). The fix, cfb54be38 on
#645 (j863), guards with a plain global checked before the Event is touched, and re-checks `is_set()` after storing the
global.

How to apply:
- Prove a race like this deterministically, never by trial counts: subclass the Event so that `set()` calls
  `signal.raise_signal` while holding the lock. A hundred load trials had not reproduced this one.
- Kill a hung probe with `timeout -s KILL`: a hung handler ignores TERM.
- Relates to [[flake-job-close-check-main-runs]]: also scan failed PR runs for the signature, and match FAIL lines only,
  not the case's `ok` lines.

*References: flake-job-close-check-main-runs*

*Anchors: `tests/run_python_suites.py::on_stop`*

*Observed 2026-11-17 (fabric-coordinator)*
