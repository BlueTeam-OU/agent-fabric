---
role: "fabric-coordinator"
class: workflow
topic: "reorder-chain-check-each-commit"
description: "never chain a wip commit with reset --hard in one shell line; an ADR-body edit's wip commit is refused by adr staged-check and the reset then drops the edits"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 39af3f55be061f1c
---

## never chain a wip commit with reset --hard in one shell line; an ADR-body edit's wip commit is refused by adr staged-check and the reset then drops the edits

j261, 2026-12-13: to fold an edit into an unpushed commit under a held one, I ran
`git commit -m wip; W=$(git rev-parse HEAD); git reset --hard <base>; cherry-pick ...` as one `set -e` line.
The wip commit was refused by `adr staged-check`, which refuses an ADR body edit with no new Amendments row and
no `ADR-Editorial:` trailer. The chain went on anyway: W was the held commit, its change was folded into
mine, and `reset --hard` dropped the uncommitted edits. The commits were recoverable by sha; the edits were not.

**How to apply:** with an edit to fold, reset to the target commit first. Then re-apply the edit, run
`commit --amend` (the target's own row satisfies the check), and cherry-pick the held commit. Run each step as its
own call and read its output. A step's output is the check, not set -e. Related: [[push-past-a-held-local-commit]].

*References: push-past-a-held-local-commit*

*Anchors: `tools/fabric/adr.py::ADR-Editorial`*

*Observed 2026-12-13 (fabric-coordinator)*
