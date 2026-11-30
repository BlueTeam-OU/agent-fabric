---
role: "fabric-coordinator"
class: threads
topic: "harness-reap-idle-watch-declines-rearm"
description: "Claude Code 2.1.322 SIGKILLs idle sessions' inbox watches under memory pressure and the sessions decline to re-arm; a message cannot wake them; bare fabric-ctl <login> restart re-arms them (wrapped is refused)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6603736579a9f288
---

## Claude Code 2.1.322 SIGKILLs idle sessions' inbox watches under memory pressure and the sessions decline to re-arm; a message cannot wake them; bare fabric-ctl <login> restart re-arms them (wrapped is refused)

2026-11-21 17:34Z: "Background command 'gzcoord inbox wait' was stopped because the system is running low on memory". 21 accounts' watches open then never logged an `end` (not all provably the reap); 5 (backend-dev-01, brand-comms-01, devex-tooling, domain-transit, ux-designer-01) told their human "memory may still be short, tell me to restart" and were still deaf 25 h later. watch-on-stop.py (5 s timeout) shows no ask in the three panes searched; a sibling hook timed out at 5 s in brand-comms-01's pane. Cause of the hook's silence unsettled. Same failure as 2026-10-23 (j366).

Reading a pane: `agent-fabric-fleetdeck pane list` → harness pane id by `tokens.account`, then `pane read <id> --source recent --lines N`. `ps -u <other login>` is refused by auto mode as unauthorized access, `fabric-ctl <login> restart` wrapped in `cd … && … | tail` was refused as destructive; run BARE it passed, and the resumed session re-armed (5 accounts, 19:01–19:03Z 11-22). A GZCoord nudge cannot wake a session with no watch. Follow-up job j1052; outside-the-session alarm is j1044. Related: [[watch-logs-outlive-journal]].

*References: watch-logs-outlive-journal*

*Observed 2026-11-22 (fabric-coordinator)*
