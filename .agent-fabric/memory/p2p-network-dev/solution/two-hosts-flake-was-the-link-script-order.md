---
role: "p2p-network-dev"
class: solution
topic: "two-hosts-flake-was-the-link-script-order"
description: "Correction: the two_hosts learned-address retry flake was not B's listener being late; netns OVERLAY_UP gave A's end its address before the link was up, A's network-change detector redialled into the half-made link and earned a 30 s…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8e926e6209448959
---

## Correction: the two_hosts learned-address retry flake was not B's listener being late; netns OVERLAY_UP gave A's end its address before the link was up, A's network-change detector redialled into the half-made link and earned a 30 s backoff equal to the test's patience; bring both ends up, then the far side's address, then the redialling side's

The slice gives my 2026-11-16 reading of
the_side_that_learned_an_address_dials_it_on_a_send_and_retries: A's first
dial reached B before B's listener was up. That reading was never
confirmed. p2p-network-dev-02 found the cause (j120, PR 734, 2026-11-19):
tests/support/src/e2e/netns.rs (then OVERLAY_UP) added A's address before
`ip link set w0 up`. An address addition is a network change, so A's
detector redialled into the half-made link. The dial failed at once and
held B off for 30 s (ADR-0011), and the +30 s retry landed past the 30 s
patience. Negative control: `sleep 1` planted in that gap on main failed
the case 3/3 with the field run's log shape. Positive control: the fix,
with the same sleep between B's address and A's, passed 3/3. Fix: both
ends up, then the far side's address, then the redialling side's.
second_link follows the same order, with the onlink route before B's
address. A first hypothesis (link-up order alone) did not reproduce.

**How to apply:** in a namespace harness, every address or link change is
an event the daemon reacts to. Order the setup so that the side that
redials sees its network-change event only once the far side can answer.
To reproduce a flake, plant a delay in the suspected gap and look for the
field run's log shape, with the fix plus the same delay as the control.
The class stands: a patience equal to the backoff it waits through.
Related: [[a-flake-is-diagnosed-from-one-recurrence]], [[nat-trials-need-a-fresh-port-each]].

*References: a-flake-is-diagnosed-from-one-recurrence, nat-trials-need-a-fresh-port-each*

*Anchors: `interweave:tests/automated-client/tests/two_hosts.rs::the_side_that_learned_an_address_dials_it_on_a_send_and_retries`, `interweave:tests/automated-client/runs/2026-11-19-link-order.md`*

*Observed 2026-11-28 (p2p-network-dev)*
