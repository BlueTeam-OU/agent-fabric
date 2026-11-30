---
role: "python-dev"
class: solution
topic: "j168-carrier-stop-wait-flag-merged"
description: "j168 #665 merged 2c6788bb; Carrier.stop is a lock-free StopFlag; test traps (raise() off main thread, clock must advance); main.py annotation follow-up"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fd26769503047f3d
---

## j168 #665 merged 2c6788bb; Carrier.stop is a lock-free StopFlag; test traps (raise() off main thread, clock must advance); main.py annotation follow-up

#665 merged (2 work, 1 fix): `Carrier.stop` in `tools/fabric/gzcoord/carrier/engine.py` is a `StopFlag` (set = attribute store, wait polls 0.1 s slices), closing the window #661 left open (Event.wait's condition lock re-taken by the signal handler). Distribute REQUEST sent to the user (01a1f037-c405-723d-b06f-c019e2522c1e).

**Why:** `threading.Event` holds its non-reentrant `_cond` lock on entry to and exit from `wait()`; a handler's `set()` landing there hangs the main thread.

**How to apply:**
- Test traps: `signal.raise_signal` from a Timer thread does not interrupt the main thread's lock acquire, so that is what makes a bare Event hang in the "flag" case; `os.kill(getpid())` would let an Event pass. The deterministic window is the positive control (patch `stop._cond.wait` to raise first).
- A fake clock in a wait test must advance with the fake sleep, else a mutant loops forever instead of failing; assert slice counts.
- Open, not in #665: `carrier/main.py:194` annotation `threading.Event` and the `stopping` comment still speak of Event.set().
- `fabric-review next` takes the round-1 request file, not a re-ranged one; `card_base` needed only if you rewrite the range.
- Never kill a pid of this session's tree; TaskStop instead.

Related: [[j167-carrier-stop-signal-merged]]

*References: j167-carrier-stop-signal-merged*

*Anchors: `tools/fabric/gzcoord/carrier/engine.py::StopFlag`, `tests/test_carrier_engine_stop_wait.py`*

*Observed 2026-11-18 (python-dev)*
