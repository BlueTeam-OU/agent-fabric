---
role: "fabric-coordinator"
class: rationale
topic: "owner-bg-reap-fix-both"
description: "Owner 2026-11-23: the inbox watch's memory-pressure reap gets both fixes — the reaper disabled for every session at launch, and agentd restarting an idle session with no watch"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6e4664494bef6e33
---

## Owner 2026-11-23: the inbox watch's memory-pressure reap gets both fixes — the reaper disabled for every session at launch, and agentd restarting an idle session with no watch

2026-11-23, the owner chose "Both" after Claude Code reaped the inbox watches of 17 idle
sessions at 07:48Z ([[bg-shell-pressure-reap-kills-watches]]).

1. The launcher sets `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` in every session's
   environment.
2. control agentd detects an idle session with no watch and restarts it, as a safety net for
   any other cause.

**Why:** the stop hook's "This is the ask" text (j366, 2026-10-23) was installed and lost to
the harness's "restart only when asked" twice. Text alone does not hold. A by-hand
`fabric-ctl <login> restart` re-armed a session in about 20s.

**How to apply:** 1 is a launcher change and reaches each session at its next launch. 2 is
python-dev's, sent as a REQUEST. Until both land, after any memory-pressure episode, run the
watch table and restart the deaf idle sessions one at a time.

*References: bg-shell-pressure-reap-kills-watches*

*Observed 2026-11-23 (fabric-coordinator)*
