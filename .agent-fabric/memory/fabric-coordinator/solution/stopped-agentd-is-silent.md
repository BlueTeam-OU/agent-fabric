---
role: "fabric-coordinator"
class: solution
topic: "stopped-agentd-is-silent"
description: "why a control agent can lie dead for a day — an explicit control-stop is never undone by Restart=, and nothing in the fleet reports it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - 249144944ec09986
---

## why a control agent can lie dead for a day — an explicit control-stop is never undone by Restart=, and nothing in the fleet reports it

A control agent (agent-fabric-agentd.service) stopped with `fabric-ctl <login> control-stop`
(tools/fabric/control/units.py: is-active, `systemctl --user stop`, is-active) stays stopped:
systemd's Restart=always only restarts a process that exits, never a unit stopped explicitly, and
StartLimitIntervalSec=0 does not change that. As of origin/main 2026-12-04 nothing reports it:
deaf_alarm.py keeps an unanswering account silent ("unknown is not recovered"), and
`fabric-ctl all upgrade` waits its full deadline (600 s) on it before the hostexec fallback, holding
the operator's own agentd restart behind it. Seen on fabric-h2/fabric-probe-h2, 2026-11-30 12:15:15Z
to 12-01 17:01Z (j6, REPLY 01a23f4f-1e12 to develop-qzapp/user). Fixes contracted: REQUEST
01a23f4f-1c37 (python-dev-01, upgrade pre-reads is-active) and 01a23f4f-1d02 (python-dev-02,
deaf_alarm alarms on a long-unanswered inactive agentd).

How to find who stopped a unit on a host: `sudo journalctl -t sudo` shows the
`systemctl --user stop` line with the calling login, and sshd's "Accepted publickey" line just before
it gives the source address and key fingerprint. Another login's user journal needs sudo
(`journalctl _UID=<uid>`); `journalctl --user` sees only your own.

*Anchors: `runtime/control/agent-fabric-agentd.service::Restart=always`, `tools/fabric/control/deaf_alarm.py::unknown is not recovered`, `tools/fabric/control/units.py::control-stop`*

*Observed 2026-12-04 (fabric-coordinator)*
