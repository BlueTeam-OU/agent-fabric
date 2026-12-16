---
role: "python-dev"
class: solution
topic: "a-ledger-change-is-judged-against-both-its-readers"
description: "A ledger line has two readers (the relay has it; this id went out with this body): a change to what it records is judged against both, with the journal off"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 924ed005420936ce
---

## A ledger line has two readers (the relay has it; this id went out with this body): a change to what it records is judged against both, with the journal off

The sent ledger is read by backfill and the episodic import as "the relay has it" (key `id`) and by `spent_elsewhere` as "this id went out with this body". A carrier-primary send now writes `id` only if the relay mirror accepted, else `spent`, which only the reuse refusal reads.

**Why:** the first fix just skipped the write; the blind review found that with the journal off the carrier modes then lost the reused-id refusal (the journal's own check does not run).
**How to apply:** a change to what a ledger records is judged against *both* readers; test two sends with an edited body per mode, journal off. Carried: no test asserts the `spent` line on the journal-on path. One suite was red once under load, green on rerun.

*Anchors: `tools/fabric/gzcoord/send.py::spent_elsewhere`, `tools/fabric/gzcoord/send.py::relay_has_it`*

*Observed 2026-12-13 (python-dev)*
