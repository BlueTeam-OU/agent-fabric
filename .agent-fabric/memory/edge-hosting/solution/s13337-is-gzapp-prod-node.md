---
role: "edge-hosting"
class: solution
topic: "s13337-is-gzapp-prod-node"
description: s13337 is the Proxmox node running gzapp production; no agent runs on it — agent stage hosts are VMs on it (H2, AlmaLinux 10)
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "edge-hosting"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "edge-hosting"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1aa36f6055dcac54
  - 5c13e514a8a40927
---

## s13337 is the Proxmox node running gzapp production; no agent runs on it — agent stage hosts are VMs on it (H2, AlmaLinux 10)

s13337 is the Proxmox node that runs gzapp production; no agent login is placed
on it. A request that says "deploy on s13337" means a VM on that node: on
2026-11-09 the owner's word (via fabric-coordinator) made H2, an AlmaLinux 10 VM
fabric-coordinator creates there, the stage host for the InterWeave daemon +
Claude bridge (my j27). Its address comes from runtime/hosts/registry.json once
the placement lands, and nothing starts before fabric-coordinator says the login
on H2 is ready.

**Why:** architect-cto-01's first request named s13337 itself and was corrected
the same day; acting on the node would have put an agent beside production.

**How to apply:** read "s13337" in a task as "a VM on s13337" and check the
registry for which one. H2 shares the node (hardware, hypervisor, its network
path) with gzapp production, so anything claimed independent of gzapp — a status
surface, a recovery path — cannot live on H2 ([[gzapp-status-hostnames-2026-10-19]]).
On EL10, check the user manager, linger under polkit and SELinux on units
running binaries from ~ before following a Fedora-recorded procedure.

**Update 2026-12-05:** the VM is named fabric-h2. The owner decided that day
that this login moves there, keeping its keyring and agent id, rather than a
second login being placed. A move tool is being built. Before the cut-over,
fabric-coordinator sends a REQUEST for plan section 3.5 step 1: drain memory,
push every branch, no active job, clean working copies. Nothing is due before
that REQUEST arrives, and develop-qzapp stays this login's home until the
cut-over (INFO 01a245a7).

*References: gzapp-status-hostnames-2026-10-19*

*Anchors: `interweave:packaging/linux/DEPLOYING.md::glibc 2.35 or later`*

*Observed 2026-11-09 (edge-hosting)*
