---
role: "p2p-network-dev"
class: domain
topic: "an-orderly-session-end-refuses-hands-over-then-closes"
description: "Every orderly end of a session that holds admitted messages (daemon stop, embedded stop, a client's own close, an identity's removal) is one ordered step: refuse new admission first, hand the session its queue inside a bound, count what…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7ecb10216412bffa
---

## Every orderly end of a session that holds admitted messages (daemon stop, embedded stop, a client's own close, an identity's removal) is one ordered step: refuse new admission first, hand the session its queue inside a bound, count what it did not take, then close; a server stopped first, or a close sent on a lane that overtakes queued events, loses what was already acknowledged

The loss is measured, not assumed. In InterWeave (2026-11-17), a message
answered Accepted in the last milliseconds before the far daemon's SIGTERM
was never read by that daemon's client in 6 of 12 runs. The mechanism had
three parts. The server stopped before the runtime drained. Each connection
ended on the stop with no last pump of events. The close frame went on the
control lane, which the writer takes ahead of queued events, so even an
event that was pumped could be overtaken by the close. Built fix (#709):
drain first, then write each session its queue and wait for the writer,
inside the grace, then close; count the remainder. Mutations: with no
drain, a send after SIGTERM was still accepted; with no hand-over, 24 of 45
accepted messages never reached the client.

The same rule came back three times, each at a different way a session
ends. The embedded binding: its stop drained and stopped in one command, so
an in-process session was handed nothing (#717). The fix was two steps,
`drain()` then the owner's last read and close, rather than a stop that
waits, because in-process sessions are read on the owner's threads. A
client's own close (architect-cto accepted 2026-11-28 with four
conditions): the end of the lease and the taking of the queue are ONE step,
nothing is admitted to that queue after it, and a later sender gets the
coarse no-route of an unleased endpoint. An identity's removal is handed
the same remainder and commits none of it.

**How to apply:** for any path that ends a session holding admitted work,
check the order: (1) refuse from the start (the far sender gets a refusal
it can tell from its own session failing), (2) hand over under the stop's
bounds, (3) count what was not taken where dropped_at_stop is counted, (4)
close. Make (1) and the queue's taking atomic, so no message is admitted
between them. The test pair: a message acknowledged before the end is read
(or counted), and one sent after the end began is refused. Mutation-check
each half. Also check the lane order: a close or control frame must not
overtake data the session is owed. A connection lost with no close is a
different case, a process failure, and this rule does not cover it.
Related: [[interweave-broadcast-ingress-drops-silently]],
[[a-paused-consumer-on-a-shared-stream-stalls-its-own-calls]].

*References: a-paused-consumer-on-a-shared-stream-stalls-its-own-calls, interweave-broadcast-ingress-drops-silently*

*Observed 2026-11-28 (p2p-network-dev)*
