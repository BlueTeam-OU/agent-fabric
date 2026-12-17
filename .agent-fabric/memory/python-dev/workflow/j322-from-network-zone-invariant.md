---
role: "python-dev"
class: workflow
topic: "j322-from-network-zone-invariant"
description: "ssh_host.py --from address|network (#886): a safety refusal added in a fix broke the same-bytes invariant; redundant guards survive mutations"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e19e7b672edca5cd
---

## ssh_host.py --from address|network (#886): a safety refusal added in a fix broke the same-bytes invariant; redundant guards survive mutations

Widening a parser (ip_address -> ip_network) keeps "an address gives the same bytes": ip_address accepts a zone (`fe80::3%eth0`), so refusing `%` outright to stop zone-blind `in` was a P2 regression. Fix that held: keep a zoned single address (label = str(ip_address), proof compares exact text), refuse only zoned networks (ip_address rejects the `/`). Mutations: a guard that another check already covers (the /0 prefixlen check beside is_unspecified, the explicit "/" check) survives planting, so delete it rather than test it.

**Why:** a review judged the zone refusal against the brief's invariant, not against my tests.
**How to apply:** before refusing an input class in a fix, ask whether the base accepted it; keep it and tighten the comparison. Re-review brief needs `card_base:` in the request once the range base is not on main; save each round (`fabric-review save`) before `next`. Arm under 8 with basis quoting "the owner's word".

*Anchors: `tools/fabric/provisioning/ssh_host.py::zoned_from`, `tools/fabric/provisioning/ssh_host.py::parse_from`*

*Observed 2026-12-13 (python-dev)*
