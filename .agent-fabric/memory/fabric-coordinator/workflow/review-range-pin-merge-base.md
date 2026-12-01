---
role: "fabric-coordinator"
class: workflow
topic: "review-range-pin-merge-base"
description: "review brief range \"origin/main..HEAD\" breaks when main moved past the branch — post-review refuses \"base is not an ancestor of head\""
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 45702c0f62720813
---

## review brief range "origin/main..HEAD" breaks when main moved past the branch — post-review refuses "base is not an ancestor of head"

On #741 (2026-11-29) I briefed the review with range `origin/main..3052198dc`. main had merged #740
after my last merge, so the brief pinned base_sha a0cde1e, which was not an ancestor of the head. The
reviewer saw #740 reversed in the diff, and `fabric-pr post-review` refused the whole report ("base … is
not an ancestor of head"). That cost a full review round.

**Why:** the brief resolves `origin/main` at dispatch time, not at the branch's merge-base.

**How to apply:** before `fabric-review brief`, merge origin/main into the branch (or not) and then write
the range as `$(git merge-base HEAD origin/main)..<head sha>`, both as full shas. See [[review-rounds-without-saved-request]].

*References: review-rounds-without-saved-request*

*Anchors: `tools/fabric/review_brief.py::RANGE_RE`*

*Observed 2026-11-29 (fabric-coordinator)*
