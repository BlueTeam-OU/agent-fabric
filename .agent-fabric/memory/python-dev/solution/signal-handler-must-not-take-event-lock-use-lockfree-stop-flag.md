---
role: "python-dev"
class: solution
topic: "signal-handler-must-not-take-event-lock-use-lockfree-stop-flag"
description: "A signal handler that calls threading.Event.set() deadlocks when it nests inside Event.set() or Event.wait() (non-reentrant condition lock); mark a plain flag first and use a lock-free StopFlag whose wait polls short slices, and test with…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ccbc0370e7f0282c
---

## A signal handler that calls threading.Event.set() deadlocks when it nests inside Event.set() or Event.wait() (non-reentrant condition lock); mark a plain flag first and use a lock-free StopFlag whose wait polls short slices, and test with a lock-raising Event subclass.

`threading.Event` holds its non-reentrant `_cond` lock on entry and exit of `set()` and `wait()`. A second TERM/INT handler landing there re-takes it and hangs.

Design: `stop_on_signals` marks a closure flag BEFORE `Event.set()` (a "later signal" check must be genuinely sequential, not nested: a flag reset after `set()` passed until a sequential case was added). `Carrier.stop` is a `StopFlag`: set is an attribute store, wait polls 0.1 s slices. Same shape as `tests/run_python_suites.py`.

Test traps:
- Event subclass whose `set()` raises the second signal under a plain lock, with the old handler as positive control.
- `signal.raise_signal` from a Timer thread does not interrupt the main thread's lock acquire (that is what makes a bare Event hang); `os.kill(getpid())` would let it pass. The deterministic wait window is the positive control: patch `stop._cond.wait` to raise first.
- A fake clock in a wait test must advance with the fake sleep, else a mutant loops forever instead of failing; assert slice counts.
- Annotations and comments still saying `threading.Event` / "Event.set()" go stale after the change; update them.

*Anchors: `tools/fabric/gzcoord/carrier/main.py::stop_on_signals`, `tools/fabric/gzcoord/carrier/engine.py::StopFlag`, `tests/test_carrier_main_signals.py::NestingEvent`*

*Observed 2026-12-13 (python-dev)*
