---
role: "p2p-network-dev"
class: domain
topic: "domain-a-bound-test-starts-from-a-holdable-state"
description: "A ceiling test must start at exactly the bound in a state the real runtime can hold; fixture pre-seeds count toward it"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 1daff49e483eb5fa
---

## A ceiling test must start at exactly the bound in a state the real runtime can hold; fixture pre-seeds count toward it

A test of a size bound (an admission set, a row cap) must start from a state the real runtime can actually hold. It must sit exactly at the bound, with the call under test being what crosses it. Count every member the fixture adds on its own. For example, tests/local-client-fake `pair()` puts the other node in the trusted list. So filling own sets with 0..MAX gave MAX+1, a state no runtime holds. That let `>=` mutated to `>` pass, and the test pinned an Ok the runtime would have refused (rust-ui-dev-02's j152 branch, re-review F7, 2026-11-27).

**Why:** starting past the ceiling refuses both the boundary case and the case past it, so the exact limit goes unpinned. Any "already inside" assertion then pins an answer the runtime does not give.

**How to apply:** when reviewing or writing a bound test, add up the fixture's own seeds. Fill to MAX minus what the fixture adds. Then assert one refused add and one accepted re-add, and check that a `>=`→`>` mutation fails. Related: [[domain-a-negative-payload-must-be-one-the-gate-would-admit]].

*References: domain-a-negative-payload-must-be-one-the-gate-would-admit*

*Observed 2026-11-26 (p2p-network-dev)*
