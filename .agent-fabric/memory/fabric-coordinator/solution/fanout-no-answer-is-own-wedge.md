---
role: "fabric-coordinator"
class: solution
topic: "fanout-no-answer-is-own-wedge"
description: "fabric-ctl all status/upgrade rows 'no answer' or 'the child ended' may be the coordinator's own InterWeave child ended as wedged mid fan-out, not the peers"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 38ca9c67e9e2650d
---

## fabric-ctl all status/upgrade rows 'no answer' or 'the child ended' may be the coordinator's own InterWeave child ended as wedged mid fan-out, not the peers

2026-12-03 (j1225): `fabric-ctl all status` gave 8 rows "no answer" (6 named "the child ended"). The cause was on develop-qzapp/user's side. Its agentd journal (`journalctl --user | grep -E "ended as wedged|not sent: the child ended"`) showed "interweave: the child answered nothing for 3 sends: ended as wedged" 26 times in hour 07Z, the hour of my own 33-account fan-outs. Every reply in flight was dropped. The next run reached the same accounts. Rule: `WEDGED_AFTER` in Child.settle, tools/fabric/gzcoord/carrier/control_link.py. Fix requested from python-dev-01 (REQUEST 01a23ab2, my job j1243).

**How to apply:** before chasing a peer that gave no answer, grep my own agentd journal for "ended as wedged". Rerun the read, or upgrade just that account. A failed row "roster: render-config did not finish within 30 s" is repaired by rerunning `fabric-ctl <login> upgrade fabric`: rerender_roster runs on every upgrade, moved or not. See [[distribution-readback-fabric-column]].

*References: distribution-readback-fabric-column*

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::WEDGED_AFTER`, `tools/fabric/control/upgrade.py::rerender_roster`*

*Observed 2026-12-03 (fabric-coordinator)*
