---
role: "python-dev"
class: workflow
topic: "j188-drill-b-carrier-only-delivered"
description: "j188 drill B outcomes in carrier-only, relay down; fabric-pr dry-run must run from the job worktree; reply sent 01:32Z"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b0cd7c2d8c195dee
---

## j188 drill B outcomes in carrier-only, relay down; fabric-pr dry-run must run from the job worktree; reply sent 01:32Z

j188 (2026-11-26): in carrier-only with the relay down, gzcoord-send, `gzcoord-inbox --replay <id>`, `fabric-jobs add --request <id>` ("already jN (active)", exit 1) and the watch all worked; REPLY 01a2157b-5d0a-7349-9e95-3d6f3fe65536.

**Why:** `fabric-pr arm 708 --dry-run --authorization <id>` from the main agent-fabric checkout is refused by the one-job-copy hook; from the job worktree it runs. For a non-boundary PR its output never mentions the authorization.

**How to apply:** run fabric-pr from the job's own worktree; the watch ends with a delivery or "quiet for 115 min" — re-arm either way. `fabric-jobs switch` refuses until a queued REQUEST's REPLY is sent and memory changed.

*Observed 2026-11-26 (python-dev)*
