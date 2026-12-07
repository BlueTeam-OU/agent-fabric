---
role: "fabric-coordinator"
class: workflow
topic: "supply-for-never-list-target-is-half"
description: "a contributor's supply aimed at a guard hook (never-list) is only half the change; its own test may be red until my guard hunk lands"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f0d7596bbebb649b
---

## a contributor's supply aimed at a guard hook (never-list) is only half the change; its own test may be red until my guard hunk lands

When I ask a contributor to speed up or change a guard hook (`runtime/claude-code/hooks/*-guard.py`,
never-list), their supply can only touch what the guard imports from their entry. Their test may
pin the end state and be red on their own branch. Run the supply's new test on its branch before
folding, and write the guard's half myself.

Seen j917/j172 (2026-12-01): python-dev-04's `for/user/j172-job-copy-guard-imports` changed
`tools/fabric/cli/table.py` only; its lazy-import test failed until my `cb37df034` made the
guard's `subprocess`/`urllib.parse` lazy (BlueTeam-OU/agent-fabric#747). The supply also
aliased `__delattr__ = __setattr__` (TypeError on del): a hand-written replacement for a
dataclass needs an equivalence test, `f92f918b9`.

Related: [[load-timeout-control-on-main]] — the same day's full run had 5 red suites, all green
run alone on head and main.

*References: load-timeout-control-on-main*

*Anchors: `runtime/claude-code/hooks/job-copy-guard.py::GitTimeout`, `tools/fabric/cli/table.py::_Frozen`*

*Observed 2026-12-01 (fabric-coordinator)*
