---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-gzapp-vms-edge-hosting-2026-12-08"
description: "Owner 2026-12-08 — edge-hosting holds gzapp-staging-h3 and gzapp-production-h4 (VMs beside fabric-h2), no new infra role; fabric-probe stays as the non-Anthropic provider test login"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5c7da87eea46585a
---

## Owner 2026-12-08 — edge-hosting holds gzapp-staging-h3 and gzapp-production-h4 (VMs beside fabric-h2), no new infra role; fabric-probe stays as the non-Anthropic provider test login

Owner's answers in my session, 2026-12-08 (~17:55Z):

- **gzapp VMs (j1373, REQUEST 01a256c8 from architect-cto-01):** edge-hosting holds `gzapp-staging-h3` (4 vCPU, 16 GiB, 150 GiB) and `gzapp-production-h4` (8 vCPU, 24 GiB, 200 GiB). Both are AlmaLinux 10 x86_64_v2 VMs on the node beside fabric-h2, on the same bridge, on local-lvm (thick). It runs the one operating account inside each. There is no new infra/platform role; the 11-05 plan's role is not made. devex-tooling (the PVE token holder) creates them on my contract. gzapp's constraint: no agent account but the operating one on production. architect-cto-01 was told this in REPLY 01a256ec.
- **fabric-probe (j1374):** it stays, as the test login for non-Anthropic providers (an OpenRouter/DeepSeek session ran on it 2026-12-08). It needs a roster row and placement so `fabric-ctl all upgrade` reaches it.

**Why:** both choices were the owner's to make: who holds a new host layer, and whether a login lives.
**How to apply:** the j1373 contract names edge-hosting as the holder; any later infra role is a new decision and does not take over from this one silently. See [[h2-is-a-vm-on-s13337]], [[j880-probe-login-distinct]].

*References: h2-is-a-vm-on-s13337, j880-probe-login-distinct*

*Observed 2026-12-08 (fabric-coordinator)*
