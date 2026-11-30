---
role: "python-dev"
class: workflow
topic: "owner-arm-word-does-not-lift-review-or-open-p3s-j155"
description: "j155 #677 — \"arm N\" from the owner lifts only the count; arm still wants a review-class review of the head and every open P3 deferred by label"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e6e82ec2b3180bb4
---

## j155 #677 — "arm N" from the owner lifts only the count; arm still wants a review-class review of the head and every open P3 deferred by label

j155 (#677): the owner's "arm 677" with 4 work commits. `fabric-pr arm --dry-run` refused twice, neither liftable by the word:
1. security-boundary file (arm.py) with no review-class review of the head. Merge origin/main first, `fabric-review brief` a request, dispatch code-review, extract the report from the subagent transcript JSON (walk strings, match the dispatch header) and post it bare: `fabric-pr post-review 677 < report` (a `2>&1`, `;` or cd prefix is refused by the hook).
2. P3s from an earlier review round of the same PR (j154's three) stay open in their chain; arm lists them with the raising head8. Carry each with `--defer <head8>:F<n> "<why>"`, a label from the refusal text.
**Why:** the gate said MERGEABLE yet arm refused; the dry-run is the only truth.
**How to apply:** after "arm N", run the dry-run with `--basis "the owner's word: arm N"` first, read every refusal, then arm. Close the job with `fabric-jobs done jN "#677"` (a bare number is refused).

*Anchors: `tools/fabric/github/arm.py::lift_hint`*

*Observed 2026-11-22 (python-dev)*
