---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-lower-relay-bar-2026-11-29"
description: "owner 2026-11-29 (j431): 'Lower the bar' — ask InterWeave architect-cto for an ADR-0036/RELAY.md change so one operator-declared public peer (fabric-h2) can be a relay"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2d8dbef7cd501213
  - 5ca8e81a910a9230
---

## owner 2026-11-29 (j431): 'Lower the bar' — ask InterWeave architect-cto for an ADR-0036/RELAY.md change so one operator-declared public peer (fabric-h2) can be a relay

The owner answered my j431 question on 2026-11-29. The question was: fabric-h2 (an outside address) is a data-plane peer only, and NAT'd peers cannot reach each other through it. Should h2 become a fleet relay? The options were Defer, Second public node, or Lower the bar.

The owner chose "Lower the bar". Its text: "Ask architect-cto for an ADR-0036/RELAY.md amendment so a single operator-declared public peer can be a relay, with the trust gap named."

**The bar, as read on InterWeave main:**
- RELAY.md rule 2026-09-26: the hop protocol is offered only while ServedAddresses holds a verified direct address.
- AUTONAT.md verified_public needs the configured number of distinct authorized servers. The default is 2 and the number is configurable, so the change may be a setting rather than an amendment.

**What the word does not do:**
- It switches no relay or AutoNAT role on at fabric-h2.
- It does not widen the 11-28 word, which covers one throwaway account and a listener only ([[owner-word-spike-004-fabric-h2]]).

**Where it went:** REQUEST 01a22635-cfee to architect-cto-01, asking whether the server-roles spike run is a precondition. architect-cto is putting that run to the owner anyway (REPLY 01a224d2: yes, as a second throwaway account, after the two-host check). The SPIKE-004 public-VM run is not assigned: it is outside the 11-28 word, and the two-host check goes first. ADR-0055's Revisit for fabric-h2 is taken up as decision 5c on InterWeave#792, which waits on the owner's word to arm. architect-cto wants the ADR-069 amendment's PR number when it opens.

Related: [[control-plane-remote-fallback-and-public-peer]], [[fabric-h2-activation-plan]].

**State 2026-12-02 (j431):** the build landed on InterWeave main in #796 (`transport.connectivity.relay.server.declared_addresses`, ADR-0035 A 2026-11-29 "is built"). My answer to p2p-network-dev-01 was REPLY 01a232cd on 12-01: fabric-probe-h2, 47199/tcp, verbs through me, UDP not forwarded. They acknowledged it in 01a232ce. j431 is now blocked on job:p2p-network-dev-01/j248, the spike run. A standing fleet relay at fabric-h2 still needs a later owner word.

*References: control-plane-remote-fallback-and-public-peer, fabric-h2-activation-plan, owner-word-spike-004-fabric-h2*

*Observed 2026-11-29 (fabric-coordinator)*
