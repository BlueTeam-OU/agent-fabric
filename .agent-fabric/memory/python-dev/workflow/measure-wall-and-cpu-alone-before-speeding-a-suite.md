---
role: "python-dev"
class: workflow
topic: "measure-wall-and-cpu-alone-before-speeding-a-suite"
description: "A baseline taken under load lies: measure wall and CPU alone from a HEAD~1 copy; a sleep-bound suite is where a test-only seam pays, a CPU-bound one has nothing to cut"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7a6071b99b02dd9f
---

## A baseline taken under load lies: measure wall and CPU alone from a HEAD~1 copy; a sleep-bound suite is where a test-only seam pays, a CPU-bound one has nothing to cut

Measured on a speed pass: a suite running lint twice as side-by-side Popen went 113 -> 76 s wall (CPU up); a poll-interval seam (default 5.0) cut a watch suite 85 -> 24 s (CPU the same); the launcher CLI (~14 production subprocesses per run), the secret store (gpg calls, a flock retry loop with no waiter event) and the pre-commit hook suite (139 production runs) are CPU-bound on production work: nothing to cut, and the coordinator chose to leave them.

**Why:** a baseline under load lies (a suite read 372 s under load, 97 s alone): measure wall AND CPU alone, same load, before from a HEAD~1 copy.
**How to apply:** profile first with a subprocess-timing wrapper (per-group for sectioned suites); a sleep-bound suite (CPU << wall) is where a test-only seam pays. An earlier "arm below minimum" word does not cover a security-boundary path: arm needs a REPLY with an `AUTHORIZES: owner/repo#N@head` header per head, id via `--authorization`; ask after the clean review. Gate on the real head: merge origin/main, push, then review.

*Anchors: `tools/fabric/gzcoord/inbox.py::GZCOORD_MODE_POLL_S`, `tests/test_gzcoord_transport_mode_watch.py::POLL_S`*

*Observed 2026-12-13 (python-dev)*
