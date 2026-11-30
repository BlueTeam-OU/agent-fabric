---
role: "fabric-coordinator"
class: workflow
topic: "large-rereview-brief-split-rounds"
description: "fabric-review next inlines the range's diff up to 64 KiB, so a re-review brief can reach 60-90 KB, too large to paste into the Agent prompt; split the round by --head, and keep fix ranges small"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 326a2967bf3383ed
---

## fabric-review next inlines the range's diff up to 64 KiB, so a re-review brief can reach 60-90 KB, too large to paste into the Agent prompt; split the round by --head, and keep fix ranges small

On #688 (j810, 2026-11-22) the round-2 re-review brief was 89 KB: the inlined range diff (DIFF_CAP 64 KiB in tools/fabric/review_rounds.py) plus the previous report. It did not fit to paste verbatim into the code-review dispatch.

What worked:
- Split the round with `fabric-review next <last request json> --pr N --head <intermediate sha>`. Each round then starts at the last posted review's head. Pass the newest `review-…-rrN.json` that `next` writes, not the original yaml, or it refuses ("a re-review starts at its last review's head").
- When even that brief was too large, the dispatch prompt only told the reviewer to read the rendered brief file whole, with nothing added. That is a departure from "verbatim in the prompt", and I told the owner. post-review accepted the reports.

**Why:** the review is only as blind as its brief. A brief that cannot be dispatched stalls the PR.
**How to apply:** keep answer commits small and re-review after each batch, not after a long series. Have subagents leave `Kind:` out of `Answers:` commits (two of them wrote `Kind: work` and inflated the work count). Related: [[review-and-guards]], [[arming-prs]].

*References: arming-prs, review-and-guards*

*Anchors: `tools/fabric/review_rounds.py::DIFF_CAP`*

*Observed 2026-11-22 (fabric-coordinator)*
