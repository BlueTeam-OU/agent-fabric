---
role: "fabric-coordinator"
class: workflow
topic: "push-before-naming-branch"
description: "never message a branch name as \"push pending\" — the session can end first and the branch never exists"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2b6e5217d912d2de
---

## never message a branch name as "push pending" — the session can end first and the branch never exists

j1336 (2026-12-07): message 01a250e8 told python-dev-01 the ADR-065 record was on branch `…/j1336-adr-065-not-reviewed`, "push pending"; the session switched before committing, so the next session found the draft uncommitted and no such branch. Fixed by commit 3176cb9f1 pushed under the announced name, plus follow-up REPLY 01a250fc.

**Why:** a contributor builds on the name it was told; a branch that does not exist stalls it silently.
**How to apply:** commit and push first, then send the branch name with its sha. Related: [[record-branch-under-merging-contributor]].

*References: record-branch-under-merging-contributor*

*Anchors: `docs/adr/history/ADR-065-amendments.md::A judgement on a path its review did not read is absent`*

*Observed 2026-12-07 (fabric-coordinator)*
