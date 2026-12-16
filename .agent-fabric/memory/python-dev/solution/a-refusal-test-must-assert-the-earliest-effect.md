---
role: "python-dev"
class: solution
topic: "a-refusal-test-must-assert-the-earliest-effect"
description: A refusal test asserts the earliest effect (no slice written, one stderr line); when a check is duplicated early and late, mutate the early one
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 18c2a47eeb515da2
---

## A refusal test asserts the earliest effect (no slice written, one stderr line); when a check is duplicated early and late, mutate the early one

An unreadable or non-object last-drain report is refused in `assemble.main()` right after `read_claims` (exit 1, one stderr line naming the file). The first test passed with the main() guard deleted, since report()'s own refusal also exits 1 naming the file; review F1 (P2) caught it. **A refusal test must assert the *earliest* effect: no slice written, one stderr line.** Other readers still treat the report as absent or mislabel it; they are safe only because the main() guard runs first.

**How to apply:** when a check is duplicated at an early and a late point, mutate the early one and see the test fail. A local full-suite red outside the touched area with CI green is named in the basis, not hidden. A `--basis` text containing "post-review" trips the bare-command hook: reword.

*Anchors: `tools/fabric/assemble.py::read_rehome_report`, `tools/fabric/assembler/report.py::read_rehome_report`*

*Observed 2026-12-13 (python-dev)*
