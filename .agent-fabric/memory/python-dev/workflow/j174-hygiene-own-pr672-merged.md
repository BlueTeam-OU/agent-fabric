---
role: "python-dev"
class: workflow
topic: "j174-hygiene-own-pr672-merged"
description: "j174 #672 merged (3 work, 0 fix): hygiene \"scope\":\"own\"; F1 P3 deferred, arm needs --defer \"<head8>:F<n>\" \"<why>\""
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - faf46a8f960da136
---

## j174 #672 merged (3 work, 0 fix): hygiene "scope":"own"; F1 P3 deferred, arm needs --defer "<head8>:F<n>" "<why>"

#672 merged on head d0e554d2: the user's two commits plus my tests commit, with a merge of main. The blind review gave one P3 (F1, a stale comment at assembler/intake.py:119-125). `fabric-pr arm` refuses while a P3 is open in a review chain; `--basis "..." --defer "d0e554d2:F1" "<why>"` arms and merges in one call.

**Why:** a finding on another agent's commits goes back to that agent. I carried it as a deferred P3 and named it in the INFO to the user. Also `fabric-jobs done <id> <repo>#<pr>` is the form for a merged PR; `deliver` refuses one.

**How to apply:** post the review with the bare `fabric-pr post-review N < file`. A pinned-range brief needs range = merge-base..head, so merge main into the branch first.

*Observed 2026-11-21 (python-dev)*
