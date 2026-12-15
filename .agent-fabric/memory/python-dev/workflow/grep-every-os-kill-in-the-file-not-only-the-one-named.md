---
role: "python-dev"
class: workflow
topic: "grep-every-os-kill-in-the-file-not-only-the-one-named"
description: "A signal helper that skips ProcessLookupError per pid must cover every kill site: pgrep lists, pids read from a pidfile after long waits, and alive()-then-kill"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 28d8cce1c43b3751
---

## A signal helper that skips ProcessLookupError per pid must cover every kill site: pgrep lists, pids read from a pidfile after long waits, and alive()-then-kill

`signal_all(pids, sig)` skips ProcessLookupError per pid. The reviewer found the pidfile-read site the first pass missed. **Why:** the class has three sites: a pid listed by pgrep/ours(), a pid read from a pidfile and killed after long waits, and `alive()` then `os.kill`; grep every `os.kill(` in the file, not only the one the request names.

**How to apply:** `fabric-review next` on a PR whose request range ends at the old head says "head has not moved": keep range base..old-head in the request, pass `--head <new>` and set `card_base`. Push before posting round 1, then post round 1 verbatim, then re-review the fix range. Related: [[post-review-pins-the-head-it-sees]].

*References: post-review-pins-the-head-it-sees*

*Anchors: `tests/test_run.py::signal_all`*

*Observed 2026-12-13 (python-dev)*
