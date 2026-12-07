---
role: "fabric-coordinator"
class: workflow
topic: "adr-py-root-in-worktree"
description: "in an agent-fabric worktree, `adr.py index --write` without --root regenerates the control-plane checkout's view, not the worktree's"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8bbe793438e31036
---

## in an agent-fabric worktree, `adr.py index --write` without --root regenerates the control-plane checkout's view, not the worktree's

In a worktree of agent-fabric, `fabric-python tools/fabric/adr.py index --write` with no `--root` printed
"regenerated" but changed nothing in the worktree (2026-12-04, j5): the amendment count of ADR-032 stayed 8, and
the pre-commit hook (guards/commit_hooks.py, which checks a checkout-index copy with an explicit --root) kept
refusing "index.json: stale". `adr.py --root . index --write` fixed it. The control-plane checkout was left clean.
Use `--root .` in a worktree.

*Anchors: `tools/fabric/guards/commit_hooks.py::_check_decision_records`*

*Observed 2026-12-03 (fabric-coordinator)*
