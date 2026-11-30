---
role: "fabric-coordinator"
class: solution
topic: "deaf-alarm-repeats-self-send"
description: "the same 'session idle and deaf' INFO arrives every ~5 min — deaf_alarm's self-addressed send fails on InterWeave, so its ledger is never written"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 30cfbfb8ce292ede
---

## the same 'session idle and deaf' INFO arrives every ~5 min — deaf_alarm's self-addressed send fails on InterWeave, so its ledger is never written

2026-11-26: deaf_alarm.py (the user timer agent-fabric-deaf-alarm, every 5 min) sends its INFO to this login. gzcoord-send exits 3 with "no roster member carries the message's TO", because the sender is not its own roster peer on InterWeave. The relay still takes a copy, and that copy is what is delivered. deaf_alarm reads exit 3 as "not sent", so `<state>/deaf-alarm.json` is never written and the same episode goes out again on every run. Evidence: `journalctl --user -u agent-fabric-deaf-alarm.service`, INFO 01a21a07 and 01a21a0d for one episode. Job j1118 holds the fix. Mitigation, 22:57Z: I wrote the ledger by hand with `{account: episode}`, the episode taken from `fabric-ctl <login> deaf --json` .deaf.episode. A `deaf_alarm.py --dry-run` afterwards printed nothing (rc 0). Remove that file when j1118 lands. Until it lands, a repeat of an episode is this defect, not a new deafness.

Related: [[stuck-agent-read-its-pane]].

2026-11-27 07:18Z: I stopped (not disabled) agent-fabric-deaf-alarm.timer on user to end the repeats; OBSERVATION 01a21b96 to python-dev-03. Restart with `systemctl --user start agent-fabric-deaf-alarm.timer` once their fix is merged and distributed. Until then: read panes (`agent_status`) myself.
2026-11-27 13:10Z: the #717 upgrade re-enabled the timer (bootstrap); its alerts now say 'one message per episode'. Left active; check with python-dev-03 (j190) whether its fix is on main before stopping it again.

*References: stuck-agent-read-its-pane*

*Anchors: `tools/fabric/control/deaf_alarm.py::LEDGER`, `tools/fabric/control/deaf.py::episode`*

*Observed 2026-11-26 (fabric-coordinator)*
