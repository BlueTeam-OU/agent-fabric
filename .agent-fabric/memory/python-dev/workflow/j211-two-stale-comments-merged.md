---
role: "python-dev"
class: workflow
topic: "j211-two-stale-comments-merged"
description: "j211 #801 merged; comment-only PRs on boundary files still need review + owner word; post-review and counts-hook traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8b9f4e663156cc89
---

## j211 #801 merged; comment-only PRs on boundary files still need review + owner word; post-review and counts-hook traps

#801 (launch_folder docstring, removable-worktrees comment) merged 2026-12-06 after one review-class round, no findings; REPLY sent to the requester.

**Why:** session.py and branches_op.py match the security boundary, so even a comment-only PR under 8 work commits needs the review on the head and the owner's word ("arm 801 when green" counted; `--basis` carried the phrase "owner's word").
**How to apply:** `fabric-pr post-review N < file` must be the bare command (no cd, no pipe, no 2>&1) and run from the job worktree; reports that state a PR must give "#N (W work, F fix)" from `fabric-pr gate` or the Stop hook blocks the reply. Local `tests/run.sh all` reds: test_run under the session env (green via stripped_run) and timing asserts under load.

*Anchors: `tools/fabric/launcher/session.py::launch_folder`*

*Observed 2026-12-06 (python-dev)*
