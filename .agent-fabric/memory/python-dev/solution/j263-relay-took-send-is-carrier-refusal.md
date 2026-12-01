---
role: "python-dev"
class: solution
topic: "j263-relay-took-send-is-carrier-refusal"
description: "a carrier-record send whose evidence row reads relay-took-send is the carrier not accepting plus the relay mirror's copy, by design; trace it from the code before suspecting a bypass"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 80d04a83e0f5fe41
---

## a carrier-record send whose evidence row reads relay-took-send is the carrier not accepting plus the relay mirror's copy, by design; trace it from the code before suspecting a bypass

In carrier-record the carrier is the primary and the relay its mirror
(`tools/fabric/gzcoord/transport/__init__.py` open_transport). When the
carrier does not accept, `send.py` still runs `via_mirrors()`; the relay
accepts and the journal row is marked without `--carrier`, which the journal
stores as its default carrier, the relay's name. `carrier_evidence.relay_took_send`
reads exactly that row, the send exits 3 and says "the relay took a copy as well"
(ADR-064 rule 7, A 2026-11-18; pinned by `tests/test_gzcoord_carrier_send.py`
around line 128). The mirror log (`gzcoord-mirror.jsonl`) is written only for
the carrier as a MIRROR, so a primary carrier's failure leaves no durable line.
carrier-only builds no relay at all, so it cannot post where no reader looks.

**Why:** the coordinator's j947 soak found one TO-ROLE send "relay-only" and
asked whether a path made the relay primary in carrier-record; it was this
designed path (REPLY 01a1f431, 2026-11-19).

**How to apply:** for a relay-took-send row, first read the sender's stderr or
carrier log for why the carrier did not accept; do not hunt a mode bypass. A
durable line for the primary's failure is an evidence-design call for the
coordinator, offered, not built.

*Observed 2026-11-19 (python-dev)*
