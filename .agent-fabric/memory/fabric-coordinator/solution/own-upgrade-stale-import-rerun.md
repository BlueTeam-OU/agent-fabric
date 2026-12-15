---
role: "fabric-coordinator"
class: solution
topic: "own-upgrade-stale-import-rerun"
description: "fabric-ctl all upgrade fabric: own account fails 'cannot import name X' when the merge adds a name a new module imports from an already-loaded one; rerun `fabric-ctl user upgrade fabric` alone"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7d7f69f500601764
---

## fabric-ctl all upgrade fabric: own account fails 'cannot import name X' when the merge adds a name a new module imports from an already-loaded one; rerun `fabric-ctl user upgrade fabric` alone

2026-12-08, upgrade to 292dfcc5 (#823): 31 accounts upgraded; `user` (the
coordinator's own, run last through hostexec to bin/fabric-op) failed with
`cannot import name 'CLAUDE_ENDPOINT' from 'gzcoord.carrier.roster'`, exit 3,
though the checkout was already at the merge. The running process had loaded
the old roster.py before the pull; the new carrier_plugin.py imported a name
only the new one has. `fabric-ctl user upgrade fabric` alone answered
`current` and installed the plugin. Related: [[own-account-upgrade]].

*References: own-account-upgrade*

*Observed 2026-12-08 (fabric-coordinator)*
