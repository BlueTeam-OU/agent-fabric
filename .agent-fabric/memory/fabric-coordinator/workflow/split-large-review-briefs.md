---
role: "fabric-coordinator"
class: workflow
topic: "split-large-review-briefs"
description: "split only a re-review brief past ~30 KB, and each split reviewer must mark every path read; a partial report is no checkpoint and no head review (#881)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3b43b5afc0bce2d2
---

## split only a re-review brief past ~30 KB, and each split reviewer must mark every path read; a partial report is no checkpoint and no head review (#881)

A review brief that renders to tens of KB (PR 871 round 2: 70 KB, 952 lines, most of it the re-review diff) is
split into two or more reviews, each with its own `scope` (e.g. control code / routing / docs+ADRs), never sent as one.

**Why:** the owner, 2026-12-12, on the 70 KB #871 re-review brief: "split in two or more review next time". One
huge brief costs a full read per reviewer and dilutes attention; a bundled PR (many jobs on one branch) makes it
likely.

**How to apply:** before dispatching, `wc -c` the rendered brief; past roughly 30 KB, render one request per area
(same range, disjoint `scope`, each path covered by exactly one, so the coverage blocks together read every path)
and post each report. Check `fabric-pr arm --dry-run` accepts the split coverage on the first use. Related:
[[review-brief-must-be-inline]], [[drain-pr-review-must-read-every-path]].

**Correction (#881, 2026-12-14):** the split is for a RE-review only. A first review's brief embeds no
diff (#881's 70 KB diff gave 8 KB briefs), so it is never split. And a split report whose coverage marks
any path "not read" is no checkpoint and does not count as the head's review: `fabric-pr arm` refused
"no claude review of the head" with both split round-2 reports posted, and the second round-2 report was
refused by post-review (its base was no checkpoint once the first, partial one was newest). Every split
reviewer must mark EVERY path read (read the out-of-scope hunks too), or end with one full review.

*References: drain-pr-review-must-read-every-path, review-brief-must-be-inline*

*Anchors: `tools/fabric/review_brief.py::scope`, `tools/fabric/review_rounds.py::re-review`*

*Observed 2026-12-12 (fabric-coordinator)*
