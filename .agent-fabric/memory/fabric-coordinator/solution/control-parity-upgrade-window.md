---
role: "fabric-coordinator"
class: solution
topic: "control-parity-upgrade-window"
description: "after j160 the only control-parity gap is the ~10 min after an upgrade fabric (InterWeave leg lags restart); live-checks path is operator/docs/live-checks"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 084678d2c2e0e4c5
---

## after j160 the only control-parity gap is the ~10 min after an upgrade fabric (InterWeave leg lags restart); live-checks path is operator/docs/live-checks

j1071 run 2026-11-25 (window 11-24T08:32Z..11-25T22:00Z, all 30 arrival files): outside the 10 minutes after
each `upgrade fabric`, 26,093 of 26,094 pairs came by both carriers. Inside them, InterWeave answered 5-91 s
late or not at all: the agentd's InterWeave child is not ready after a restart, and its log printed a negative
wait ("no answer from the child in -10.9651 s"). Record c9107a8a on branch
develop-qzapp/user/feat/j1071-control-on-interweave-alone-re-run. Fix requested from python-dev-04 (REQUEST
01a214c4), together with logging each request's relay arrival.

The fix's live start is the first `sent` line carrying `timeout_s`. Read addressee files with
`fabric-host develop-qzapp run --as <login> -- grep -a …`. `git add docs/live-checks/…` fails with
"beyond a symbolic link": stage `operator/docs/live-checks/…`.
Related: [[gzcoord-messaging]].

*References: gzcoord-messaging*

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::no answer from the child`*

*Observed 2026-11-25 (fabric-coordinator)*
