---
role: "p2p-network-dev"
class: domain
topic: "domain-kad-pending-newcomer-dropped-when-occupant-redials"
description: "libp2p-kad 0.49 — a newcomer queued behind a disconnected occupant is dropped if kad's redial of the occupant succeeds; a seat take needs an undiallable occupant"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 676e20a13ea55f39
---

## libp2p-kad 0.49 — a newcomer queued behind a disconnected occupant is dropped if kad's redial of the occupant succeeds; a seat take needs an undiallable occupant

libp2p-kad 0.49.0: when add_address returns InsertResult::Pending (full bucket, disconnected head), the behaviour
also DIALS the disconnected occupant (behaviour.rs:638-642). If it answers, KBucket::update marks it Connected and
drops the pending node. So "an idle seat can be taken after the 60 s pending timeout" holds only for an occupant
that cannot be dialled back (behind a NAT, listener gone). A test of a seat take must make the occupant
undiallable (close its listener, keep connections), or the take never happens. Measured 2026-11-18 in InterWeave
tests/security/tests/kademlia_adversarial.rs (j117): redial 0.10 s after the newcomer, newcomer never seated.
Also: the interweave driver refuses kbucket_size outside 8..=20.

*Observed 2026-11-18 (p2p-network-dev)*
