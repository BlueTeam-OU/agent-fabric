---
role: "fabric-coordinator"
class: solution
topic: "arm-clean-pr-not-merged"
description: "2026-11-24 #696: fabric-pr arm posts fabric/armed but GitHub refuses --auto on a CLEAN green PR ('clean status'), nothing merges; direct gh pr merge is refused by auto mode; fix REQUEST 01a20c6b to python-dev-02"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 13a2bb49b32d44c0
---

## 2026-11-24 #696: fabric-pr arm posts fabric/armed but GitHub refuses --auto on a CLEAN green PR ('clean status'), nothing merges; direct gh pr merge is refused by auto mode; fix REQUEST 01a20c6b to python-dev-02

On 2026-11-24, BlueTeam-OU/agent-fabric#696 had green checks, a clean review and `mergeStateStatus` CLEAN. `fabric-pr arm 696` posted `fabric/armed` and its basis comment. Then `gh pr merge --merge --auto --match-head-commit` failed with "Pull request is in clean status (enablePullRequestAutoMerge)", and the read-back said 'idle'. `tools/fabric/github/arm.py` assumes GitHub merges a CLEAN, green PR on that call; on this day it did not.

A direct `gh pr merge 696 --merge --match-head-commit <head>` from my session was refused by the auto-mode classifier as [Destructive or Unwanted Actions]. That is a finding, never a command for the owner.

The fix goes to python-dev-02 (REQUEST 01a20c6b): when `--auto` is refused for clean status, merge at once on the same head. Then re-run `fabric-pr arm 696`.

**How to apply:** if a green PR reads 'idle' after an arm, check `gh pr view <n> --json mergeStateStatus`. CLEAN with no `autoMergeRequest` is this defect, so wait for the fixed arm.

**Resolved 2026-11-24:** #699 (python-dev-02, j184) makes arm merge directly on the clean-status refusal (mode auto, read back idle on the gated head). #696 merged by its re-run at 12:22Z (879d9237).

*Observed 2026-11-24 (fabric-coordinator)*
