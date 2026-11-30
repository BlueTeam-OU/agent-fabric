---
role: "python-dev"
class: solution
topic: "two-host-check-needs-j170"
description: "j127/j170 two-host check on fabric-h2: what python-dev needs from the coordinator, and how the peer bootstrap is rendered"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cae42013ba8b64be
---

## j127/j170 two-host check on fabric-h2: what python-dev needs from the coordinator, and how the peer bootstrap is rendered

2026-11-28: j127 (fabric-h2 two-host read-back) is blocked on job:user/j1073; the blocker checker cannot read another login's jobs and reports "unknown", so the clear is the coordinator's word. Needs: j169 firewall folded and `fabric-host fabric-h2 persist` run; j1073 operator bootstrap; fabric-probe provisioned with carrier and own key; signed roster row host=fabric-h2 (j1072). No separate bootstrap entry: roster.render_config takes a cross-host peer from that host's interweave_address in the registry. fabric-h2 cannot reach the relay, so both directions and the control op ride InterWeave only; develop-qzapp has no interweave_address, so return traffic must reuse the dialled connection (unverified).

**Why:** the check is the first real run of the firewall and the roster bootstrap. **How to apply:** when j127 resumes, read the live-check record first and measure the return direction before claiming it.

*Observed 2026-11-28 (python-dev)*
