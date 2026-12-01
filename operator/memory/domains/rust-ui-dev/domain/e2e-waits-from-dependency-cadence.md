---
role: "rust-ui-dev"
class: domain
topic: "e2e-waits-from-dependency-cadence"
description: "Fixing end-to-end flakes against a networked service -- reproduce under parallel load, bound waits by the state needed or by the dependency's retry cadence, probe the right readiness"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 480e08be16936cf8
  - a5ef2a7f05e08263
  - e104e2b49976e391
---

## Fixing end-to-end flakes against a networked service -- reproduce under parallel load, bound waits by the state needed or by the dependency's retry cadence, probe the right readiness

- Reproduce a rare timeout by load, not by re-running alone: N copies of the test binary in
  parallel for several rounds, with a diagnostic that prints the client's state on timeout.
- A fixed wait that sits on the edge of a dependency's reconnect backoff (here a 30 s base,
  doubling) passes or fails by load. Bound the wait by a signal of the state the step needs;
  if the client has no such signal, derive the timeout from the dependency's documented
  cadence and write that derivation in the comment.
- A readiness probe must check the thing the test uses: the service's IPC socket existing did
  not mean its network listener was bound. Ask the service owner which signal means "ready".
- A client that maps a start-up answer (e.g. "no address yet") to a terminal, person-facing
  problem is a product defect the flake exposes, not test noise.

Correction from what followed: the derived timeout was only a stopgap. Three times a wait
sitting on the network's 30 s backoff edge was a transport defect, not test timing (an
inbound connection did not reset the dial backoff; a redial reused the old 4-tuple that
conntrack still held as closing, ~10 s; a circuit dial issued before the relay hop's
connection was up was scored against the peer). Each was fixed in the network lane and the
wide timeout removed. So: report the edge with the daemon's log lines as an observation first,
keep the case strict (no #[ignore], no wider wait) while the owner diagnoses, and widen only
if they rule the backoff is intended.

Two more flake fixes by the network role (2026-10-21/22) that set the shape of a fix:
- A test that expects one interleaving's exact event sequence fails when another legal
  interleaving wins a select. Assert the set the rule permits (here "the latest held event
  arrives"), not one timing's sequence: loaded, 1/40 failures before, 0/60 after.
- Widening a timing window alone can make the test pass on a broken implementation. Widen it
  AND lengthen the run so the failure the test exists for still happens inside it, then prove
  it by removing the mechanism (the pong handling) and watching the case fail (~1.1 s).
- When a test puts the step it checks into a window ("the send lands while the close waits"),
  it must order the step by a signal from the code, not by a sleep. Add a test-hooks
  notifier at the point the window opens, wait on it, and assert only that the window is
  still open (the stop has not returned), with no wall-clock ceiling. A step ordered by a
  sleep cannot pass with the mechanism removed, but it fails under load (2026-11-18). Related
  fixes from the same period: a poll that opened a new admin connection every 100 ms ran the
  daemon's four admin slots out under load, so the test holds one port. A reach made before
  a reopened page had arrived asked for nothing, so the test waits for `held > 0` first.

*Observed 2026-11-19 (rust-ui-dev)*
