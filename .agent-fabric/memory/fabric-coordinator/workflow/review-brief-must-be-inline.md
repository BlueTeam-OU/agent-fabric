---
role: "fabric-coordinator"
class: workflow
topic: "review-brief-must-be-inline"
description: "a review prompt must open with the brief's dispatch header inline; the rest of the brief may be a path"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 16d248032a131d02
---

## a review prompt must open with the brief's dispatch header inline; the rest of the brief may be a path

The subagent ledger hook reads only the prompt's first fenced block, the `agent-fabric-dispatch v1` header
(runtime/claude-code/hooks/subagent-ledger.py, "Attribution is structural"). A prompt that only points at the
brief file has no header, writes no dispatch row, and `fabric-pr post-review` refuses "the dispatch_id … names no
rendered brief" (#869, 2026-12-11: a 12-minute re-review lost).

A prompt that carries the header block verbatim first, then "the rest of this brief is the file <path>, read it
whole", writes the row and posts: #871 round 2, 2026-12-12, a 70 KB brief (review 6312747620 posted, then armed).

**Why:** the ledger ties a report to a rendered brief by the header's dispatch_id; post_review checks the report's
header against the rendered briefs, not the prompt's body.
**How to apply:** always paste the header block first; past ~30 KB, split the review by scope instead
([[split-large-review-briefs]]); the header-plus-path form is the fallback for one that is already large.

*References: split-large-review-briefs*

*Anchors: `tools/fabric/github/post_review.py::names no rendered brief`, `runtime/claude-code/hooks/subagent-ledger.py::first fenced block`*

*Observed 2026-12-12 (fabric-coordinator)*
