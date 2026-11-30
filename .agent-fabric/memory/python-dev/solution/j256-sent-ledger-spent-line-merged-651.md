---
role: "python-dev"
class: solution
topic: "j256-sent-ledger-spent-line-merged-651"
description: "gzcoord-sent.jsonl has two jobs (relay has it; id spent with this body); #651 split them with an \"id\" vs \"spent\" key"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7157b496e51dc1ad
---

## gzcoord-sent.jsonl has two jobs (relay has it; id spent with this body); #651 split them with an "id" vs "spent" key

In `tools/fabric/gzcoord/send.py` the sent ledger is read by backfill and episodic_import as "the relay has it" (key `id`) and by `spent_elsewhere` as "this id went out with this body". #651 (j256+j257, merged 2026-11-18): a carrier-primary send writes `id` only if the relay mirror accepted, else `spent`, which only the reuse refusal reads.

**Why:** the first fix just skipped the write; the blind review found that with GZCOORD_JOURNAL=off the carrier modes then lost the reused-id refusal (the journal's own check does not run).
**How to apply:** a change to what the ledger records is judged against both readers; test two sends with an edited body per mode, journal off. Carried: no test asserts the `spent` line on the journal-on path. One suite (interweave_only_config) was red once under load, green on rerun.

*Anchors: `tools/fabric/gzcoord/send.py::spent_elsewhere`, `tools/fabric/gzcoord/send.py::relay_has_it`*

*Observed 2026-11-18 (python-dev)*
