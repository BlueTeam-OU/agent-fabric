---
role: "fabric-coordinator"
class: workflow
topic: "test-run-tmpdir-fallback-full-run"
description: "a full local tests/run.sh shows FAILED_SUITES=2 — sibling corpus lint plus test_run's \"TMPDIR is a fresh af-t.* directory under XDG_RUNTIME_DIR\" case; neither is the branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6a10ef37892dab49
---

## a full local tests/run.sh shows FAILED_SUITES=2 — sibling corpus lint plus test_run's "TMPDIR is a fresh af-t.* directory under XDG_RUNTIME_DIR" case; neither is the branch

On develop-qzapp, 2026-12-09 (j1383, branch of #842 at 3017d342b), a full `tests/run.sh` ended
"1 suite(s) FAILED" with the python runner's `FAILED_SUITES=2`. The two were:

- the corpus lint walking sibling working copies (clean with `lint.py --no-siblings`), and
- `tests/test_run.py`'s case "TMPDIR is a fresh af-t.* directory under XDG_RUNTIME_DIR, not the session's":
  the run's TMPDIR was `/tmp/af-t.*`. `tests/run.py` keeps the run in the runtime dir only with 2 GB free,
  and the runtime dir is a 2.4 GB tmpfs, so under a concurrent run it falls back to /tmp and the
  case fails. `python3 tests/test_run.py` alone passed.

A `tests/test_reads_live.py: FAILED (exit 1)` line in the log is fixture output inside test_stripped_run (the
file does not exist), not a failing suite. Find the real ones with an awk over the `== tests/` blocks' last
lines. Related: [[suite-red-on-sibling-lint]], [[suite-count-failed-before-blaming-lint]].

*References: suite-count-failed-before-blaming-lint, suite-red-on-sibling-lint*

*Anchors: `tests/test_run.py::TMPDIR is a fresh af-t.* directory under XDG_RUNTIME_DIR`*

*Observed 2026-12-09 (fabric-coordinator)*
