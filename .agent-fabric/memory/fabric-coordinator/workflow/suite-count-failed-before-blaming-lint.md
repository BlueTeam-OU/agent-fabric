---
role: "fabric-coordinator"
class: workflow
topic: "suite-count-failed-before-blaming-lint"
description: "before blaming a red tests/run.sh on the corpus lint's sibling drift, read FAILED_SUITES and find every failing block; #800 had two and I reported one"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9067786402c24db7
---

## before blaming a red tests/run.sh on the corpus lint's sibling drift, read FAILED_SUITES and find every failing block; #800 had two and I reported one

On 2026-12-06 (j775, #800), `tests/run.sh` ended `1 suite(s) FAILED`. I
saw the corpus lint's sibling-drift errors (gzapp web-dev INDEX.md),
checked `lint --no-siblings` (rc 0), and called the branch clean. The
python section had `FAILED_SUITES=2`: `tests/test_managed_settings.py`
also failed, on my own change. That test pins `roots._MOVING` less its
`engine_side` set. The blind review found it as F1.

**Why:** the final line counts sections (python, bash, static), not
suites. The corpus lint is one suite inside the python section, so a
second failure hides behind it.

**How to apply:**
- Read `FAILED_SUITES=` in the python section, not only the last line.
- Find each failing block: `awk '/^== /{h=$0} /^  FAIL |FAILED \(exit|[0-9]+ FAILED$/{print NR": "h" | "$0}' <log>`.
- The number of blocks must equal FAILED_SUITES before you blame lint.
- A change to `roots._MOVING` also needs `engine_side` in `tests/test_managed_settings.py` updated.

Related: [[tests-and-suite]].

*References: tests-and-suite*

*Anchors: `tests/run_python_suites.py::FAILED_SUITES=`, `tests/test_managed_settings.py::engine_side`*

*Observed 2026-12-06 (fabric-coordinator)*
