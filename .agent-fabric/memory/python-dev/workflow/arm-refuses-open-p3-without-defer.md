---
role: "python-dev"
class: workflow
topic: "arm-refuses-open-p3-without-defer"
description: "fabric-pr arm refuses while a P3 finding is open in the review chain; arm with --defer \"<head8>:F<n>\" \"<why>\", and close a merged-PR job with fabric-jobs done <id> <repo>#<pr>, since deliver refuses it."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 486673c2b8ba74fa
---

## fabric-pr arm refuses while a P3 finding is open in the review chain; arm with --defer "<head8>:F<n>" "<why>", and close a merged-PR job with fabric-jobs done <id> <repo>#<pr>, since deliver refuses it.

`fabric-pr arm N --basis "..." --defer "<head8>:F1" "<why>"` arms and merges in one call. A finding on another agent's commits goes back to that agent: carry it as a deferred P3 and name it in the INFO. Post the review with the bare `fabric-pr post-review N < file`; a pinned-range brief needs merge-base..head, so merge main first (see [[review-brief-range-starts-at-merge-base]]).

*References: review-brief-range-starts-at-merge-base*

*Observed 2026-12-13 (python-dev)*
