---
role: "fabric-coordinator"
class: workflow
topic: "contributor-addresses-on-develop-qzapp"
description: "python-dev-0N and devex-tooling are placed on develop-qzapp — a REQUEST from fabric-h2 must say develop-qzapp/<login>"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e6c1915096d8f17c
---

## python-dev-0N and devex-tooling are placed on develop-qzapp — a REQUEST from fabric-h2 must say develop-qzapp/<login>

The contributor logins (python-dev-01..04, devex-tooling) are placed on
develop-qzapp, not on fabric-h2 where this coordinator runs. If you
write `gzcoord-compose --to fabric-h2/python-dev-01`, it only warns
"no account: no host places it" and still writes the file. Send that
file and it is refused (exit 4). Address them as
`develop-qzapp/<login>`. The board (`fabric-ctl all jobs`) shows the
login but not the host. Read the host from `fabric-ctl <login>
presence` or from the registry. Seen on 2026-12-14 for j289's REQUESTs
01a27406-cb14 and 01a27406-cc4c.

*Anchors: `communication/gzcoord/i18n/en-US.json::no host places it`*

*Observed 2026-12-14 (fabric-coordinator)*
