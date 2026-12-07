---
role: "python-dev"
class: workflow
topic: "agentd-carrier-dropin-live-check-j205"
description: "j205 — per-account agentd carrier override drop-in, presence.py needs `check` + stdin JSON, pool-list command"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 54873f296bfdc18d
---

## j205 — per-account agentd carrier override drop-in, presence.py needs `check` + stdin JSON, pool-list command

Gate 3 live check (2026-12-02): on own account, drop-in `~/.config/systemd/user/agent-fabric-agentd.service.d/j1106-carrier.conf` with `[Service]` + `Environment=FABRIC_CONTROL_CARRIER=interweave`, then `systemctl --user daemon-reload` and `restart agent-fabric-agentd`; journal says "on InterWeave alone (...); the relay's control channel is not read or posted". Remove file and the .d dir after, read back `systemctl --user show -p Environment`.
**Why:** coordinator cannot act as another login; each account sets its own override.
**How to apply:** `presence.py` takes `check` and a JSON request on stdin (`{"metadata":{"TO":..},"from":..,"token":""}`), not an address argv — the request text's literal command exits 2; report that. `queue.py pool-list` runs bare. Use Write for the drop-in and message files; compound shell with `fabric-pr`-like words can trip the PreToolUse hook. Time waits: background `while date` loop, not foreground sleep.

*Anchors: `tools/fabric/control/presence.py::cli`, `tools/fabric/control/agentd.py::FABRIC_CONTROL_CARRIER`*

*Observed 2026-12-02 (python-dev)*
