---
role: "fabric-coordinator"
class: solution
topic: "partial-clone-lazy-fetch-secret-scan"
description: "a slow git object walk with low CPU in a blob:none clone is serial lazy fetches (~2.2 s each), not disk"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4480d2c506b26d9c
---

## a slow git object walk with low CPU in a blob:none clone is serial lazy fetches (~2.2 s each), not disk

A `blob:none` partial clone (interweave on fabric-h2) fetches each absent blob on first touch: one `git fetch --filter=blob:none --stdin` child per object, ~2.2 s apiece over ssh, serially. `rev-list --objects` and `cat-file --batch` both trigger it. Symptom: wall time far above CPU time (4m38s wall vs 6 s CPU), and bursts of `.promisor` packs written in the same minute. Diagnose with `GIT_TRACE2_EVENT` (count `fetch` children) and `rev-list --objects --missing=print` (count `?` lines). `--missing=allow-promisor` and `GIT_NO_LAZY_FETCH=1` (git ≥ 2.44) stop it. The fix landed in `tools/fabric/guards/secret_values.py` (j22, ADR-012 rule 9 A 2026-12-04, docs/live-checks/2026-12-04-fabric-h2-partial-clone-lazy-fetch.md). Any other guard that reads blobs in a managed clone needs the same treatment.

*Anchors: `tools/fabric/guards/secret_values.py::NO_LAZY_FETCH`, `tools/fabric/guards/secret_values.py::--missing=allow-promisor`*

*Observed 2026-12-04 (fabric-coordinator)*
