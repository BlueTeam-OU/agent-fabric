---
role: "fabric-coordinator"
class: workflow
topic: "review-next-needs-commit-card-base"
description: "fabric-review next refuses a round-1 request whose range base is origin/main; save the round first and add card_base"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9e5376062790eab8
---

## fabric-review next refuses a round-1 request whose range base is origin/main; save the round first and add card_base

`fabric-review next REQUEST --pr N` needs two things the first round leaves undone (PR 778, 2026-12-04):
1. `fabric-review save N 1 < report` first, or it says "no round saved".
2. A `card_base: <sha>` in the request when its `range` base is a ref like `origin/main`: copy round 1's `base_sha` from its dispatch header.

**Why:** the re-review recovers round 1's card from a commit, and `origin/main` has moved by then.
**How to apply:** write round 1's request with `range: <base sha>..<head sha>`, or add `card_base` before running `next`. A `$S` scratch variable beside `<` in these calls is refused by the post-review guard on accounts still on a pre-a3d696c6d hook ([[post-review-guard-false-word-refusal]]): spell the paths out.

*References: post-review-guard-false-word-refusal*

*Anchors: `tools/fabric/review_rounds.py::card_base`*

*Observed 2026-12-04 (fabric-coordinator)*
