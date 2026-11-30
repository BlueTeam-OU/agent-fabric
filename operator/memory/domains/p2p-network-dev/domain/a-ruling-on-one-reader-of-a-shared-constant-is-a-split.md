---
role: "p2p-network-dev"
class: domain
topic: "a-ruling-on-one-reader-of-a-shared-constant-is-a-split"
description: "When a decision changes a timing or limit constant for one behaviour (a redial ceiling, a backoff), list every reader of that constant first; a reader the ruling leaves 'unchanged' gets its own constant, or the edit changes it silently"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4102b5203f45dd71
---

## When a decision changes a timing or limit constant for one behaviour (a redial ceiling, a backoff), list every reader of that constant first; a reader the ruling leaves 'unchanged' gets its own constant, or the edit changes it silently

A retry or backoff constant in a p2p stack tends to have several
readers that were the same number by coincidence. InterWeave, 2026-11-14,
the owner's "30 seconds maximum" for redialling a returned peer:
RETRY_CEILING_MS (300 s -> 30 s) was also read by three things the
ruling said stay unchanged or did not mention:
- the AutoNAT re-test schedule (architect-cto's ruling split it into
  RETEST_BASE_MS / RETEST_CEILING_MS, 30 s .. 5 min, in autonat_driver.rs);
- the relay-hop route hold, which reused the peer's retry delay. With
  that delay flat at 30 s, the hold would have gone flat too. I split it
  into its own `route_hold_ms` ladder (connection_manager.rs);
- the profile's address_backoff_min/max defaults, which a test pins to
  the constants. They had to move with them, together with the schema and
  the example profile.

**How to apply:** before you edit the constant, grep its name and every
function that computes from it. For each reader, write down whether the
ruling covers it. A reader marked "unchanged" gets its own named
constant or function in the same change, plus a test of its old value.
Then the reply to the ruler lists the readers and says which moved.
Related: [[a-mirroring-store-takes-the-providers-shape-and-aging]] (count-equal is not shape-equal).

*References: a-mirroring-store-takes-the-providers-shape-and-aging*

*Observed 2026-11-17 (p2p-network-dev)*
