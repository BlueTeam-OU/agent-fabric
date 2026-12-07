---
role: "fabric-coordinator"
class: solution
topic: "move-cutover-ping-needs-rerender"
description: "move_agent.py --cut-over --from: the ping fails peer-untrusted until the fleet (the coordinator first) re-renders the roster; run fabric-ctl all upgrade fabric after the placement merge, retry singly under load"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a4d46b59335f575d
---

## move_agent.py --cut-over --from: the ping fails peer-untrusted until the fleet (the coordinator first) re-renders the roster; run fabric-ctl all upgrade fabric after the placement merge, retry singly under load

The first real move (edge-hosting to fabric-h2, j715, 2026-12-07) went as follows:
- `move_agent.py edge-hosting --to fabric-h2 --cut-over --from develop-qzapp` started the target's agentd and both InterWeave units.
- Its `fabric-ctl edge-hosting ping` then failed 6 times with "the daemon refused it: peer-untrusted". The coordinator's own InterWeave profile had been rendered from the old roster and did not trust the new PeerId.
- Nothing in the move or cut-over re-renders the coordinator's (or any peer's) carrier. Only `fabric-ctl all upgrade fabric` does.
- After the upgrade, my own profile held the new PeerId, and ping answered in 77 ms.

Order that works:
1. Merge the roster.
2. `--cut-over`: exit 3.
3. Merge the placement.
4. Pull the target account's own clone on the target host (its carrier reads roster and registry from it).
5. `--cut-over --from <source>`: exit 1 on the ping alone is expected.
6. `fabric-ctl all upgrade fabric`, run bare. With a `> file` redirect, auto mode refused it as Destructive.
7. Ping again.

At load ~14-19 most accounts' carrier restarts timed out at 10 s. Retry them one account at a time.

Hold any fleet upgrade between the roster merge and the cut-over. A bootstrap on the target restarts agentd early.

Each merge re-drifts the second host's managed settings. The owner's install script is needed after the last merge.

Defect to raise with python-dev (move_cutover.py): re-render the coordinator's carrier before the ping, or say "peer-untrusted: upgrade the fleet" in place of "did not answer". Related: [[edge-hosting-move-to-fabric-h2]], [[owner-word-j715-arm-both-2026-12-07]].

*References: edge-hosting-move-to-fabric-h2, owner-word-j715-arm-both-2026-12-07*

*Observed 2026-12-07 (fabric-coordinator)*
