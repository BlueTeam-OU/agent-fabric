---
role: "fabric-coordinator"
class: solution
topic: "agentd-liveness-is-exact-argv"
description: "telling whether an account's control agent (agentd) runs from the process table — a substring match also counts manual --self/--once runs"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e8ae383aa98aa312
---

## telling whether an account's control agent (agentd) runs from the process table — a substring match also counts manual --self/--once runs

An account's control agent is running only when a process of that login has the unit's ExecStart
as its whole command line: the interpreter, a path ending in tools/fabric/control/agentd.py, and no
further argument (runtime/control/agent-fabric-agentd.service:22).
`pgrep -f tools/fabric/control/agentd.py` also matches a hand-run `agentd.py --self` / `--once`, and any
shell whose command line merely contains the path, so a dead daemon can read RUNNING.

Fixed by python-dev-02 (j208, b7311ab75, merged with #784 on 2026-12-06): deaf_alarm.py AGENTD_PATTERN is
`^/usr/local/bin/fabric-python [^ ]+/tools/fabric/control/agentd\.py$`. Read back live on fabric-h2
2026-12-06: anchored pattern matched the daemon and a fake argv-exact process, refused a fake `--self`
one-shot; the substring matched both plus three unrelated shells. Whole fleet on 2a38b0be1 at that read.
A hand check uses the same anchored regex, never the substring. Related: [[fleet-hold-miss-invisible]].

*References: fleet-hold-miss-invisible*

*Anchors: `tools/fabric/control/deaf_alarm.py::AGENTD_PATTERN`, `runtime/control/agent-fabric-agentd.service::ExecStart`*

*Observed 2026-12-06 (fabric-coordinator)*
