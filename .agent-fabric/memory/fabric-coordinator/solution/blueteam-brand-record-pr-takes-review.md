---
role: "fabric-coordinator"
class: solution
topic: "blueteam-brand-record-pr-takes-review"
description: "In blueteam.brand every PR, a lone decision record included, needs the review class on its head before fabric-pr arm; the remit now says so"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: blueteam.brand
    working_copy: blueteam.brand
derived_from:
  - 095278cc343b0932
---

## In blueteam.brand every PR, a lone decision record included, needs the review class on its head before fabric-pr arm; the remit now says so

blueteam.brand's arm.json (agent-fabric `operator/projects/blueteam.brand/integration/gh/arm.json`)
has no `direct` block and no `record_paths`, so a PR that is only a `brand/decisions/` record still
needs the review class on its head. gzapi.brand is different: a record-only PR there arms on the
owner's word. `fabric-pr arm 9 --dry-run` confirmed it on 2026-12-03. It refused with "no
review-class review of the current head", although the PR touched only `.agent-fabric/`. The
brand-comms remit says this since blueteam.brand#9 (job j685). The paragraph was written fresh,
because the j615 scratchpad draft (`j239-review-para.diff`) no longer existed. Related:
[[blueteam-brand-arm-no-ci]].

*References: blueteam-brand-arm-no-ci*

*Observed 2026-12-03 (fabric-coordinator)*
