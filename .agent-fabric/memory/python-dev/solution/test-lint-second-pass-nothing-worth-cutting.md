---
role: "python-dev"
class: solution
topic: "test-lint-second-pass-nothing-worth-cutting"
description: "j140 second pass — test_lint's remaining 163 lint starts are sequential one-file rewrites; test_run needs a runner seam; closed no-artifact"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c77b2923dbada128
---

## j140 second pass — test_lint's remaining 163 lint starts are sequential one-file rewrites; test_run needs a runner seam; closed no-artifact

After bfb5dd12 landed on main (squash of the first j140 cut), a re-run of the same REQUEST found 163 `run_lint` calls left, top cases `case_i18n_dictionary_is_complete…` (14) and `case_locale_file_shape` (12). They rewrite one file (`locale.json`, `ka-GE.json`) in sequence; batching needs one fixture dir per variant, ~10 starts (~4 s of ~67 s CPU). Judged not worth it; replied to the requester and closed j140 `--no-artifact`.

**Why:** the third speed request on these suites should start from this, not re-profile ([[test-lint-cost-is-lint-process-starts-test-run-is-runner-waits]]).
**How to apply:** a branch equal to main after a squash merge looks like "no work": check `git branch -r --contains <sha>` and `git log origin/main -- <file>` before assuming a PR is owed.

*References: test-lint-cost-is-lint-process-starts-test-run-is-runner-waits*

*Anchors: `tests/test_lint.py::case_locale_file_shape`*

*Observed 2026-11-17 (python-dev)*
