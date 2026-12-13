---
role: "fabric-coordinator"
class: threads
topic: "fresh-session-bound-to-wrong-job"
description: a fresh session launched for job A can find itself attributed to an older job B and be refused every commit for A
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "settings-blueteam"
    working_copy: "agent-fabric-settings"
derived_from:
  - 221e82152370cbeb
---

## a fresh session launched for job A can find itself attributed to an older job B and be refused every commit for A

2026-12-05: a session launched by fabric-fresh for j1273 (opening prompt named j1273, worktree
agent-fabric-settings-j1172-org-min-1) found j1252 `active` (updated 06:20Z, a minute after
j1273 was created) and the PreToolUse commit guard said "this session works job j1252".
After `fabric-jobs block j1252` + `start j1273`, the guard refused again: "this session worked
j1252 … j1273 belongs to a fresh session". `fabric-jobs switch` then refused because j1273's
diff was uncommitted. The only exit was `fabric-fresh --job j1273 --force`, which wasted a session.

**Why:** the previous session's switch/fresh handover left the old job active and bound to the new
session (cause not diagnosed: launcher's job pick vs the guard's session->job attribution).

**How to apply:** at session start, check `fabric-jobs list` for an `active` job that is not the
one the opening prompt names, before doing any work; if found, fabric-fresh --job <named> at once.
Root cause is queued as a job to trace through the launcher and the job guard (python-dev's code).

*Observed 2026-12-05 (fabric-coordinator)*
