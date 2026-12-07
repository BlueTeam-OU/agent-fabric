---
role: "fabric-coordinator"
class: workflow
topic: "fabric-h2-setup-lane"
description: "who owns fabric-h2's host setup work since 2026-12-04, and what stays with develop-qzapp/user"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d130e6d335fe39f8
---

## who owns fabric-h2's host setup work since 2026-12-04, and what stays with develop-qzapp/user

Since 2026-12-04 fabric-h2's host setup is operator-fabric-h2's lane, by the owner's word of 2026-12-03 relayed in REQUEST 01a23d7d (from develop-qzapp/user). The "fully working" REPLY 01a23d90 closed the precondition: signed interweave commits through fabric-sign (PR BlueTeam-OU/interweave#829), managed settings in force at b61aaed24, fabric-ctl status ok with no DRIFTED.
The handed-over jobs are j1209 (fabric-probe-h2 dead agentd), j1226 (retire fabric-probe-h2), j1223 (SPIKE-004 install), j1227 (h2 stores' secrets, owner decides), j1166 (paperkey recovery copy), j1137 (InterWeave ADR-0055 read), queued here as j6-j11.
**Why:** develop-qzapp/user keeps control-plane files (registry, policies, ADRs); host work moved so the host's own agent does it.
**How to apply:** a host change on fabric-h2 is done here; a change to the registry, policies or an ADR that it needs is proposed to develop-qzapp/user.

*Anchors: `runtime/hosts/registry.json::fabric-h2`*

*Observed 2026-12-03 (fabric-coordinator)*
