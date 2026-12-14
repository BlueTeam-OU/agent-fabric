---
role: "python-dev"
class: solution
topic: "outbox-holds-until-receipt-not-only-unreachable-j212"
description: "j212 #858 — a prose claim about the sender's outbox must say \"until the addressee carrier's receipt after its journal append\", never \"only while unreachable\""
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 53a3851a40731b7a
---

## j212 #858 — a prose claim about the sender's outbox must say "until the addressee carrier's receipt after its journal append", never "only while unreachable"

A message to a login with no session is kept by the addressee's carrier in its journal; the sender's outbox holds the delivery until that carrier's receipt (carrier/record.py:13-16, engine.py:498-505, 536-539). Journal refusal, NotInRoster/blocked refusals and the sender's own daemon being down also keep it outstanding, so "only while unreachable" is wrong (review P3 on #858). Operator abandon also ends a delivery without a receipt.

**Why:** a wording-only job still drew a P3 because an exclusive "only" is a checkable claim.
**How to apply:** when writing prose about delivery state, check record.py's contract header and avoid "only". Stale copies left for the coordinator: gzcoord-send SKILL.md:190-191 and ADR-030:119-120 still say "relay". `fabric-pr arm` took the owner's "arm N" for count only; the review of the head was still needed. `tests/run.sh` takes section names, not file paths.

*Anchors: `tools/fabric/gzcoord/carrier/record.py::A delivery is DONE on its receipt`*

*Observed 2026-12-10 (python-dev)*
