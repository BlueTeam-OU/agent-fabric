---
role: "fabric-coordinator"
class: solution
topic: "new-upgrade-step-runs-next-upgrade"
description: "a step a merge adds to `upgrade fabric` does not run in the upgrade that delivers it: each account's agentd runs the OLD upgrade code; run the step's own action across the fleet after"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 968bd774a5132072
---

## a step a merge adds to `upgrade fabric` does not run in the upgrade that delivers it: each account's agentd runs the OLD upgrade code; run the step's own action across the fleet after

2026-12-08, #823 added `interweave-plugin-install` as upgrade fabric's last
step. `fabric-ctl all upgrade fabric` reported 31 accounts `upgraded`, yet
edge-hosting's account had no plugin (its report 01a25651): each account's
upgrade ran in its agentd's pre-merge code, which has no such step, and the
agentd restarts on the new code only after replying. Only my own account,
re-run alone afterwards, got it. Remedy: after the delivering upgrade, run
the step's own op (`fabric-ctl all interweave-plugin-install`), or a second
`upgrade fabric`. Related: [[own-upgrade-stale-import-rerun]],
[[distribution-readback-fabric-column]].

*References: distribution-readback-fabric-column, own-upgrade-stale-import-rerun*

*Observed 2026-12-08 (fabric-coordinator)*
