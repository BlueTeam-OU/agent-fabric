---
role: "python-dev"
class: solution
topic: "mirror-log-and-journal-refusal-j166"
description: "j166 #659 — gzcoord-mirror.jsonl + evidence `mirror` section + fabric-status carrier line; lock-file, lint-name, fixture and review-brief traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6081bc7c527b89b3
---

## j166 #659 — gzcoord-mirror.jsonl + evidence `mirror` section + fabric-status carrier line; lock-file, lint-name, fixture and review-brief traps

#659 (merged 2026-11-18): the carrier mirror's refusal is kept in `gzcoord-mirror.jsonl` (arrivals.MirrorLog: {mid,t,outcome,reason}, outcomes absent/not-carried/failed/no-answer, 256 KiB bound), collected as evidence section `mirror` (meta `mirror_log`, failing alone like `watch`), read by `parity.load_mirror` into a miss's cause; `position.journal_refusals` + `status.carrier_journal` print the not_journaled count only when nonzero.
Traps found: (1) a trim that renames the log needs a lock on a separate `.lock` file, not the log's inode; (2) generic files (tools/fabric/control, status.py) may not name the project "InterWeave" even in docstrings — lint, caught only by test_roots_readers/test_project_import in the full suite; (3) test_control_ctl pins the usage text against tests/fixtures/ctl-usage.txt; regenerate it when a verb's help changes; (4) a new Adapter state ("no-answer") breaks fakes in test_gzcoord_transport and test_gzcoord_carrier_adapters, which my targeted runs missed — run the full suite before the first review; (5) the id-shaped but non-UUIDv7 message id must be DROPped not counted skipped (a skipped line makes the account's log "not collected"); (6) a security-boundary PR under 8 work arms only with "the owner's word" in the basis AND a review-class review of the exact head, so a late fixture commit costs another re-review; (7) a long re-review brief can be given to the review class as a file path with the dispatch block verbatim, which worked.
**Why:** each cost a review round or a red CI. **How to apply:** run tests/run.sh before dispatching the first review; keep the head fixed after the last review.

*Anchors: `tools/fabric/gzcoord/carrier/arrivals.py::MirrorLog`, `tools/fabric/status.py::carrier_journal`*

*Observed 2026-11-18 (python-dev)*
