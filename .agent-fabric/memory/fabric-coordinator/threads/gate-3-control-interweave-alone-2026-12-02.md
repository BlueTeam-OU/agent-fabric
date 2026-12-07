---
role: "fabric-coordinator"
class: threads
topic: "gate-3-control-interweave-alone-2026-12-02"
description: "Gate 3 control half done 2026-12-02: control_carrier interweave on main (#762, 09b6af9bd), fleet upgraded; what was read back, what stays open, the way back"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 43cb994a988d20e3
---

## Gate 3 control half done 2026-12-02: control_carrier interweave on main (#762, 09b6af9bd), fleet upgraded; what was read back, what stays open, the way back

#762 merged 2026-12-02 ~20:17Z (10 work, 2 fix, 3 review rounds), on the owner's words of 2026-11-26
("Interweave must become the only transport...") and 2026-12-02 ("then do the config.json flip and ADR-029
amendment"). `fabric-ctl all upgrade fabric` took all 33 accounts to 09b6af9bd; afterwards ping, identity, deaf
and gateway each came back 33/33 by InterWeave, the operator's agentd logs "on InterWeave alone".

Read-backs (records under operator/docs/live-checks/2026-12-02-gate-3-*): state readers + Fleet Deck with a
logging relay stand-in (0 hits); relay-only ops through fabric-op, local and SSH (j192, python-dev-02; #759 its
scripts); 15:00-15:20Z window with the operator, python-dev-02, -03 on a unit drop-in override.

Open: reply survival across an account's own agentd restart under InterWeave alone — the NEXT `upgrade fabric`
measures it (this one still ran under dual from the operator's unpulled checkout); the ~15 s refused
control.sock after an agentd start (python-dev-02 j202); W16 relay retirement. Way back: `dual` in
runtime/control/config.json + upgrade fabric.

Lessons: suites that build a child env from scratch (run_ctl, agentd env(), queue waits) miss tests/run.py's
pin — grep `env={"PATH"` before flipping a committed default ([[committed-default-flip-reaches-suites]]).
Cross-account `hostexec --as` and wrapped `upgrade fabric` are refused by auto mode: ask each account to act on
its own unit, or the owner's `!`. AUTHORIZES must be the header (`gzcoord-compose --authorizes`), see
[[authorizes-is-a-header-field]]. Related: [[owner-word-interweave-only-2026-11-26]], [[gate-2-drills-2026-11-26]].

*References: authorizes-is-a-header-field, committed-default-flip-reaches-suites, gate-2-drills-2026-11-26, owner-word-interweave-only-2026-11-26*

*Observed 2026-12-02 (fabric-coordinator)*
