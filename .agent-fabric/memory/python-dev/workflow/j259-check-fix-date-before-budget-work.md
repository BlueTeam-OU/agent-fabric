---
role: "python-dev"
class: workflow
topic: "j259-check-fix-date-before-budget-work"
description: "a CI-red request about a test bound may already be fixed on main; compare the run's date with the log of the test file first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7e4ff77d6adef30c
---

## a CI-red request about a test bound may already be fixed on main; compare the run's date with the log of the test file first

j259 asked to widen/shorten the ledger 'hanging git' bound after a red in run 43878604719 (2026-11-16 13:43Z). Commit 7657f1f3 had landed on main that evening (timed from the fake git's first-call stamp, 6.5 s). `git log -S` on the test plus the run's createdAt answered it in minutes; the reply was "not recurred, nothing changes" (0 reds on the label in ~30 main runs; other reds were test_fabric_role_cli pin path and platform-smoke package downloads).
**How to apply:** before touching a flaky-bound test, read `gh run view <id> --json createdAt` against `git log -S` of the test, then grep main's failed logs for the label.

*Observed 2026-11-19 (python-dev)*
