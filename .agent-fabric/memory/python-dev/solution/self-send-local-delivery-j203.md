---
role: "python-dev"
class: solution
topic: "self-send-local-delivery-j203"
description: "j203 #754 — carrier delivers a TO-own-address send locally; real journal echoes it; contract doc outside entry; arm needs --defer on a P3 chain"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4f4e598201aa2f15
---

## j203 #754 — carrier delivers a TO-own-address send locally; real journal echoes it; contract doc outside entry; arm needs --defer on a P3 chain

Carrier.send (tools/fabric/gzcoord/carrier/engine.py) now keeps a send whose TO is the sender's own address via `keep_arrival` (shared with `finish`): carried 1, queued 1, posted 0, nothing queued or on the wire; journal failure is NotRecorded (queued 0). Guard: verified own row, not BROADCAST, not a retired type. The real `episodic.inbound` treats an own-FROM copy with an outbound row as an echo ("same", no inbound row), so a fake journal must model that or the test proves the fake. An old engine oracle pinned a self TO as carried 0; the owner's decision replaced it.
**Why:** deaf_alarm's INFO from the coordinator's own login was refused (exit 3) every 5 min on a carrier-only host.
**How to apply:** `communication/gzcoord/docs/` is outside python-dev's entry (only tests/scripts): a contract fix there is a coordinator follow-up; `fabric-pr arm` refuses an open P3 in a review chain unless `--defer "<head8>:F<n>" "<why>"`. A fix commit needs a new review on the head even for P3-only fixes (gate wants claude on the head). Post-review must be the bare command with `< file`; briefs: re-review request must omit previous_findings.

j204: `fabric-pr arm 754 --authorization <id> --defer 4173c924:F3 "<why>" --basis ...` — dry-run first, then the same line; merged on the coordinator's word with 1 work commit. `fabric-jobs done` needs "agent-fabric #754", not `pr:754`.

*Anchors: `tools/fabric/gzcoord/carrier/engine.py::addressed_to_self`, `tools/fabric/gzcoord/carrier/engine.py::keep_arrival`*

*Observed 2026-12-02 (python-dev)*
