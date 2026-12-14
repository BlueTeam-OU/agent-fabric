---
role: "fabric-coordinator"
class: workflow
topic: "switch-activation-counts-as-worked"
description: a job switch activated counts as worked by this session, even if blocked at once; the commit guard then refuses any other job here
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - af88e1e22d4f7729
---

## a job switch activated counts as worked by this session, even if blocked at once; the commit guard then refuses any other job here

2026-12-12 (j71): j71 blocked on a QUESTION; `fabric-jobs switch` activated j72 and I blocked it at once (same source), then
switched again to j73. When the REPLY arrived minutes later I paused j73, re-started j71 and edited — and the PreToolUse
commit guard refused `git commit`: "This session worked job j72 … j71 belongs to a fresh session" (ADR-037 rule 3).

**Why:** the guard counts every job this session made active, not the ones it changed files for.
**How to apply:** before `switch`, block every job sharing the blocker myself (`fabric-jobs block jN --on request:<id>`), so switch
never activates it. A reply that unblocks a job after a switch means `fabric-fresh --job jN`, not editing here; if edits were
already made, leave them uncommitted in the job's worktree with the message under its git dir and say so in the job's note.
Related: [[switch-prefers-unblocked-over-blocking]], [[switch-locks-session-out-of-prior-job]].

*References: switch-locks-session-out-of-prior-job, switch-prefers-unblocked-over-blocking*

*Anchors: `bin/fabric-jobs::switch`*

*Observed 2026-12-11 (fabric-coordinator)*
