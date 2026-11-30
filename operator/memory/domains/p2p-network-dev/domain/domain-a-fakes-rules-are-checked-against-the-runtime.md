---
role: "p2p-network-dev"
class: domain
topic: "domain-a-fakes-rules-are-checked-against-the-runtime"
description: "when a fake or stand-in gains a new dimension (e.g. per-endpoint trust), trace each rule to the runtime function it mirrors; the fake's own tests only agree with the fake"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - aaa78e5710004091
---

## when a fake or stand-in gains a new dimension (e.g. per-endpoint trust), trace each rule to the runtime function it mirrors; the fake's own tests only agree with the fake

A fake or stand-in that grows a new dimension drifts from the runtime one rule at a time, and its own tests cannot catch the drift because they were written from the same reading. In tests/local-client-fake, per-endpoint trust was added (two review rounds, 2026-11-26 and 2026-11-27) with several mismatches:
- the fake's endpoint directory filtered on enabled, advertised and leased only, while the runtime's `advertised_for` also drops an endpoint whose own inbound set refuses the querier (P2);
- the bound tests started past the runtime's ceiling.

**Why:** a fake is trusted by every client test built on it. A rule it gets wrong becomes a client behaviour no real daemon has.

**How to apply:** when reviewing a fake's new dimension, open the runtime function for each rule the fake implements and compare branch by branch. Ask for a conformance case that runs on both the fake and the real bindings for every rule that differs. Related: [[domain-stand-in-holds-the-seams-shape]], [[domain-a-bound-test-starts-from-a-holdable-state]].

*References: domain-a-bound-test-starts-from-a-holdable-state, domain-stand-in-holds-the-seams-shape*

*Observed 2026-11-27 (p2p-network-dev)*
