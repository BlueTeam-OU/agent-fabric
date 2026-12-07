---
role: "python-dev"
class: workflow
topic: "four-small-items-j202"
description: "j202 #748: rf-string {0,8} trap, lookbehind scope on LEFTOVER, suite verdict line, header-only AUTHORIZES, post reviewer report verbatim"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b3cd655023feb0df
---

## j202 #748: rf-string {0,8} trap, lookbehind scope on LEFTOVER, suite verdict line, header-only AUTHORIZES, post reviewer report verbatim

j202 (#748, merged 2026-12-01): verify launch filter, artifacts.py `pr<N>` in a branch name, arm_policy description check, queue.py comment.

- In an `rf"..."` regex a quantifier `{0,8}` must be written `{{0,8}}`; otherwise it is formatted to a tuple and the pattern silently matches nothing.
- A lookbehind added to fix one alternative must sit on that alternative only: on all of LEFTOVER it silenced other-host `/pull/N` URLs and `test_jobs_sweep` went red (review F1).
- `tests/run.sh` log: the verdict is the last `suite(s) FAILED` / `FAILED_SUITES=` line, never an `all passed` line from a sub-suite. A `cmd > log &` wrapper's task notice is the launcher, not the suite.
- `test_drift` fails on clean main on this host (an inbox token exists); `test_shim` flakes under load.
- A security-boundary PR under 8 commits needs the coordinator's REPLY with `AUTHORIZES:` as a HEADER line (`gzcoord-compose --authorizes`); in the body it grants nothing. Counts: the review-fix commit is "fix", not "work".
- Post the reviewer's report exactly as returned, never condensed (the coordinator asked); a bare `fabric-pr post-review` text in a Bash command trips the guard, so write files with Write/Edit.
- `fabric-review next` needs a `range` of two full SHAs in the request, and `fabric-review save <pr> <round> < report` first.

*Anchors: `tools/fabric/jobsparts/artifacts.py::LEFTOVER`*

*Observed 2026-12-01 (python-dev)*
