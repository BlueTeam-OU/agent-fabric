---
role: "python-dev"
class: solution
topic: "drill-verdicts-judge-copies-per-carrier-and-keep-unknown-unknown"
description: "Carrier/relay drill and parity reports must judge delivery copies per carrier (interweave exactly 1, relay at most 1, never summed) and say 'none' only when the source log was collected whole; otherwise 'not collected' (three-state…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5967b124cfbe676a
---

## Carrier/relay drill and parity reports must judge delivery copies per carrier (interweave exactly 1, relay at most 1, never summed) and say 'none' only when the source log was collected whole; otherwise 'not collected' (three-state properties).

- carrier-record mirrors every message to the relay and the watch reads the relay page after the carrier's wait, so a sound carrier-outage drill shows one interweave copy plus one relay copy. Summing carriers fails every pair. Judge per carrier (interweave exactly 1, relay at most 1); a relay-only pair fails.
- A report property is three-state: False on any violation, None if any pair was not collected, else True. "none" is said only for a collected account whose deliveries name the id and whose backfill log was collected whole; a collection without the sender reads "not collected". Unknown stays unknown, and an older collection (no file) must still compute.
- A section stop marks only the evidence it feeds incomplete (report stop: backfill_log and relay_outage; drill stop: relay_outage; backfills stop: backfill_log); a page-limited `skipped` takes max() over pages.
- Hostile numbers: a huge integer `delay_s` raises OverflowError in `math.isfinite`; catch, skip and count.
- Test world: a shared world that still serves a carrier record makes a later "quiet" check depend on it; give each such check its own World.

*Anchors: `tools/fabric/gzcoord/carrier/parity.py::carrier_outage`, `tools/fabric/gzcoord/carrier/parity.py::relay_record`*

*Observed 2026-12-13 (python-dev)*
