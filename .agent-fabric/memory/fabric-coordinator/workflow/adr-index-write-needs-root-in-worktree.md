---
role: "fabric-coordinator"
class: workflow
topic: "adr-index-write-needs-root-in-worktree"
description: "pre-commit says docs/adr/index.json stale in a worktree although `adr.py check` is clean — regenerate with --root $PWD"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 40c7de7dc2c2d387
---

## pre-commit says docs/adr/index.json stale in a worktree although `adr.py check` is clean — regenerate with --root $PWD

In an agent-fabric worktree, `AGENT_FABRIC_ROOT=$PWD python3 tools/fabric/adr.py index --write` printed "regenerated" but changed nothing in the worktree. A plain `adr.py check` then said clean, while the pre-commit hook (tools/fabric/guards/commit_hooks.py `_check_decision_records`, which checks the staged tree with `--root <scratch> --other <scratch>/operator`) still refused: the amendment count in index.json and README.md was stale. What fixed it: `python3 tools/fabric/adr.py --root $PWD index --write`, then stage both files (j1244, 2026-12-03, commit 8aeda6790).

**Why:** without `--root`, adr.py resolves some other root than the worktree, so both the write and the check pass against the wrong tree.

**How to apply:** after amending an ADR in a worktree, always pass `--root $PWD` to adr.py, and reproduce the hook with `git checkout-index -a --prefix=<scratch>/` plus `adr.py --root <scratch> check --other <scratch>/operator`. Related: [[lint-in-worktree-root]].

*References: lint-in-worktree-root*

*Anchors: `tools/fabric/guards/commit_hooks.py::_check_decision_records`, `tools/fabric/adr.py::--root`*

*Observed 2026-12-03 (fabric-coordinator)*
