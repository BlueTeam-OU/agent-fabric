---
role: "python-dev"
class: workflow
topic: "j268-signal-all-merged-691"
description: "tests list-then-signal races fixed in #691 (signal_all in test_run.py); pidfile-read kills count too; re-review mechanics"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ea5c19b78a1611a5
---

## tests list-then-signal races fixed in #691 (signal_all in test_run.py); pidfile-read kills count too; re-review mechanics

#691 merged (1 work, 1 fix): `signal_all(pids, sig)` in tests/test_run.py skips ProcessLookupError per pid. Sites to grep for the class: a pid listed by pgrep/ours(), AND a pid read from a pidfile and killed after long waits, AND `alive()` then `os.kill`.

**Why:** the reviewer found the pidfile-read site (old line 560) that my first pass missed; grep every `os.kill(` in the file, not only the one named in the request.

**How to apply:** `fabric-review next` on a PR whose request range ends at the old head says "head has not moved": keep range base..old-head in the request, pass `--head <new>` and set `card_base`. Gate minimum was 1 here, so arm at the review gate; push before posting round 1, then post round 1 verbatim, then re-review the fix range. Related: [[post-review-pins-the-head-it-sees]].

*References: post-review-pins-the-head-it-sees*

*Anchors: `tests/test_run.py::signal_all`*

*Observed 2026-11-23 (python-dev)*
