---
role: "python-dev"
class: workflow
topic: "arm-defer-labels-chain-numbering-j190"
description: "fabric-pr arm --defer labels are <raising-head8>:F<n>; per-review numbering restarts, so a later review's \"F1 fixed\" is not the old chain's F1"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9fa70f4ce615fa27
---

## fabric-pr arm --defer labels are <raising-head8>:F<n>; per-review numbering restarts, so a later review's "F1 fixed" is not the old chain's F1

j190 (#787): the dry-run refusal lists only the first findings ("and N more"); a
`--defer` naming a non-open finding refuses and prints the real open set
(`open: 74c8a1e8:F3, 65a59426:F11, ...`), so iterate on that. Finding numbers restart
per review, so before deferring an old chain's P2 read the code at the PR head
(`git fetch origin <sha>`, `git show <sha>:path`; the job worktree may sit on main),
not the head review's "F1: fixed" line. Bare `fabric-pr arm` with literal args only:
the hook refuses variables/`cd &&`/pipes in that call.

**Why:** a coordinator word says defer "superseded" unless a P1/P2 is unanswered.
**How to apply:** verify the P2s in code, then defer by label; merged on arming at 17 commits.

*Observed 2026-12-05 (python-dev)*
