---
role: "fabric-coordinator"
class: rationale
topic: "platform-ops-role-owner-word"
description: "owner 2026-12-13 named a new role platform-ops and its login platform-ops-gzapp for gzapp's staging/production hosts and their hypervisor; production gated by a separate key"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ef38be17ef7851b
---

## owner 2026-12-13 named a new role platform-ops and its login platform-ops-gzapp for gzapp's staging/production hosts and their hypervisor; production gated by a separate key

Owner, 2026-12-13: a new role `platform-ops` (not a widened edge-hosting) and its first login
`platform-ops-gzapp`. The login lives on fabric-h2 and reaches the `op` user on gzapp-staging-h3 and
gzapp-production-h4 over ssh; h3/h4 are reached hosts, not placements. Production deploys are gated on the
owner's word; staging is free. edge-hosting keeps DNS/TLS/edge in front of them.

Second answer the same day: platform-ops is also the 2026-11-05 "infra/platform" role and holds the
hypervisor layer (the Proxmox node carrying h3, h4 and fabric-h2), kept apart from the VMs (gzapp
ADR-044 §5 rule 12: a hypervisor credential is no way into a VM). The production gate is a fence: two
ssh keys, h3's and h4's, both under the owner's passphrase (gzapp ADR-044 §5 rule 13); h4's is loaded
into the key agent only on the owner's word and removed after.

**Why:** edge-hosting's charter stops before the origin, and its failure-domain idea argues against one role
running both the edge and the origin. A key on a production `op` is a new seam beside ADR-048 rule 8's
coordinator exception. gzapp ADR-044 §2.8 already fixed the custody: never the pass store or
`fabric-secrets sync`; fabric-h2 must have no unencrypted swap and no stored core dumps (both fail as of
2026-12-13: LVM swap in clear, systemd-coredump storing).

**How to apply:** job j263 — record first, then charter/brief/catalog/gzapp taxonomy, then new_agent.py after
merge. fabric-h2's address is DHCP (ens18 auto), so `from=` on h3/h4 is the narrowest network
([[fabric-h2-ssh-host-provisioned]], j261) unless a reservation is made; rule 10's per-VM firewall keeps the
other VM out.

gzapp's architect-cto-01 answered 2026-12-13 (REPLY 01a26fbf): bind `infra/platform/` only (planned, not yet in
the tree); `deploy` is shared with edge-hosting, not moved; tools/release, infra/local and docs/operations stay
out. They amend gzapp ADR-044 §2.8 by role once the login is placed and ADR-074 is accepted. gzapp ADR-044's
2026-12-08 history note had edge-hosting holding both VMs (an earlier relayed owner word), and the 12-13 word
replaces that. Jobs: j268 (fabric-h2 swap/coredump), j270 (gzapp binding), j271 (placement + ADR-069 + tell the
architect).

*References: fabric-h2-ssh-host-provisioned*

*Observed 2026-12-13 (fabric-coordinator)*
