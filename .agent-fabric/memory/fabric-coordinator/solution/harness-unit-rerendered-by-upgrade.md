---
role: "fabric-coordinator"
class: solution
topic: "harness-unit-rerendered-by-upgrade"
description: "A change to runtime/control/agent-fabric-harness.service reaches accounts through fabric-ctl all upgrade fabric alone; read it back with systemctl --user show"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 276eca21d0454dd6
---

## A change to runtime/control/agent-fabric-harness.service reaches accounts through fabric-ctl all upgrade fabric alone; read it back with systemctl --user show

j1360, 2026-12-08: after #826 added `OOMPolicy=continue` to `runtime/control/agent-fabric-harness.service`, `fabric-ctl all upgrade fabric` (32/32 to 6a4b9b342) re-rendered `~/.config/systemd/user/agent-fabric-harness.service` (mtime of the upgrade) and `systemctl --user show agent-fabric-harness.service -p OOMPolicy,NeedDaemonReload` read `continue`, `no` on my own account, with no bootstrap and no harness restart. Unlike a settings entry ([[new-settings-entry-needs-bootstrap]]), no extra step is needed.

fabric-ctl has no verb that reads another account's unit properties, so another account's read-back is only by this same code path, unless one is added.

*References: new-settings-entry-needs-bootstrap*

*Anchors: `runtime/control/agent-fabric-harness.service::OOMPolicy=continue`*

*Observed 2026-12-08 (fabric-coordinator)*
