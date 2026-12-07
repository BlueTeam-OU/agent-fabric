---
role: "fabric-coordinator"
class: workflow
topic: "h2-port-47132-kept-open"
description: "owner 2026-12-06: keep the provider forward of 47132 to fabric-h2 open after the probe left — a freed roster port is the next login's"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 27f7dd34ffe4e467
---

## owner 2026-12-06: keep the provider forward of 47132 to fabric-h2 open after the probe left — a freed roster port is the next login's

On 2026-12-06 the owner said to keep the provider's forward of port 47132 to fabric-h2 open. The port belonged to fabric-probe-h2, which was stripped, and #795 removed its roster row. j1290's title had said that forward "can go". That was wrong.

**Why:** carrier ports come from one roster range, 47100-47199, and whoever admits a login picks any port no row holds (runtime/hosts/README.md step 16). So a port freed by a retired login is the obvious one for the next login placed on that host.

**How to apply:** when a login leaves a host, never recommend closing its provider port forward. Say only that nothing listens on the port now. Whether to shrink the provider's port set is the owner's call.

*Anchors: `runtime/interweave/roster.json::port_range`*

*Observed 2026-12-06 (fabric-coordinator)*
