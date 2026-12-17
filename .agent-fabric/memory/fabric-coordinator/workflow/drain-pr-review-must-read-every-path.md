---
role: "fabric-coordinator"
class: workflow
topic: "drain-pr-review-must-read-every-path"
description: "a drain PR's blind review counts for arm only if its coverage block marks every path read; a script-checked 'default: not read' is a partial review, counted nowhere"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 219ead45dab03928
---

## a drain PR's blind review counts for arm only if its coverage block marks every path read; a script-checked 'default: not read' is a partial review, counted nowhere

#813 (drain 2026-12-07, ~410 memory paths): two posted reviews checked the
slices by script and marked `"default": {"status": "not read"}`. Both were
listed as partial: the gate kept `claude ✗` and `fabric-pr arm` refused "no
review-class review of the current head", boundary or not (gate 4b reads the
same rows). A third review whose brief's Scope said every path must be read
(slices read as their added/changed lines in the diff, batched by directory)
marked `default: read` and counted; arm passed at once.

**How to apply:** for a drain PR, put the full-coverage fact in the request's
`scope:` before the first dispatch, so round 1 counts. The brief's open-finding
list drops a partial review's findings' judgements, and `--defer` names each
finding by the head it was raised on (`03a4c1f5:F2`, not the current head).
Related: [[drain-reset-to-pr-base-not-head]].

*References: drain-reset-to-pr-base-not-head*

*Anchors: `tools/fabric/github/pr_review_status.py::names every path "read"`*

*Observed 2026-12-07 (fabric-coordinator)*
