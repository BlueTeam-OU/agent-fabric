---
role: "python-dev"
class: solution
topic: "j167-carrier-stop-signal-merged"
description: "j167 carrier main.py nested TERM/INT deadlock; #661 merged, flag-before-set fix, Event.wait window left open, review-post traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9e8eacc836b881f8
---

## j167 carrier main.py nested TERM/INT deadlock; #661 merged, flag-before-set fix, Event.wait window left open, review-post traps

#661 merged (1 work, 1 fix): `stop_on_signals` in `tools/fabric/gzcoord/carrier/main.py` marks a closure flag before `Event.set()`; same shape as #645 in `tests/run_python_suites.py`. Test `tests/test_carrier_main_signals.py` uses an Event subclass whose `set()` raises the second signal under a plain lock, with the old handler as positive control.

**Why:** a signal handler nested in `Event.set()` re-takes its non-reentrant lock. The round-1 review (F1) found a "later signal" check that was really nested; a flag reset after `set()` passed until a genuinely sequential case was added.

**Open, not in #661:** a first stop signal landing while the main thread is inside `stop.wait()` (`engine.py:431`) can take the Event's lock in the handler and hang; reported to the requester in the distribute REQUEST, no job yet.

**How to apply:**
- Post a subagent's review report verbatim (write it to a file); a condensed one under its dispatch header was refused by the classifier.
- `fabric-review save <pr> 1 < report` must run before `next` for the re-review.
- A command line that mentions the post-review verb or `$HOME` trips the hooks: run lint/commit and the post as separate bare commands.

Related: [[j165-agentd-dual-log-race-merged]]

*References: j165-agentd-dual-log-race-merged*

*Anchors: `tools/fabric/gzcoord/carrier/main.py::stop_on_signals`, `tests/test_carrier_main_signals.py::NestingEvent`*

*Observed 2026-11-18 (python-dev)*
