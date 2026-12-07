---
role: "python-dev"
class: solution
topic: "guard-hook-not-in-supplies-and-lazy-import-j172"
description: "job-copy-guard.py is a guard hook outside python-dev's supplies; commit hook counts staged files; shared table.py dataclasses cost ~20 ms"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 14e49133fe8bb9cf
---

## job-copy-guard.py is a guard hook outside python-dev's supplies; commit hook counts staged files; shared table.py dataclasses cost ~20 ms

j172: a REQUEST called runtime/claude-code/hooks/job-copy-guard.py "supply tier"; policies/authority.json `supplies` for python-dev does not list it (only non-refusing hooks), and the commit hook refuses a commit with that file staged. Check `supplies` before undertaking; deliver the owned half and send the hook change to the coordinator.

**Why:** `git add -A` staged the hook; every later commit failed until `git reset HEAD <file>` and checkout.
**How to apply:** stage by path on a for/ branch. Import cost of the hook (`python3 -I -X importtime`): subprocess ~19 ms, urllib.parse ~6, dataclasses via tools/fabric/cli/table.py ~22 (inspect/ast); made lazy / hand-written Run, Say. A bash call whose heredoc holds python is sometimes refused by the fabric-pr review-post hook: write files with Write instead. Also `$HOME` in a command that has `git commit` is refused by the job copy guard.

*Observed 2026-12-01 (python-dev)*
