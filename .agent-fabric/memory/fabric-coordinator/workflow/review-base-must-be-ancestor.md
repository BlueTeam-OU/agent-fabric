---
role: "fabric-coordinator"
class: workflow
topic: "review-base-must-be-ancestor"
description: "fabric-pr post-review refuses a report whose brief base (origin/main at brief time) is not an ancestor of the head; merge origin/main right before fabric-review brief"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ed7e31e31cbdbd9
---

## fabric-pr post-review refuses a report whose brief base (origin/main at brief time) is not an ancestor of the head; merge origin/main right before fabric-review brief

`fabric-review brief` pins `base_sha` to origin/main as last fetched. If main moved after the branch's last
merge, `fabric-pr post-review` refuses the finished report ("base … is not an ancestor of head …") and the
whole round is lost; the reviewer also sees main's new commits reversed in the two-dot diff. Seen on #789
round 1 (2026-12-05): merged main at 7404136a0, #777 landed, brief base 7c4d3cdc6, ~13 min review wasted.

**Why:** the gate checks that the review covers exactly the head's range on top of current main.

**How to apply:** right before `fabric-review brief`: `git fetch`, `git merge origin/main`, push, then brief and
dispatch with no fetch in between. Related: [[review-next-needs-commit-card-base]].

*References: review-next-needs-commit-card-base*

*Anchors: `tools/fabric/review_brief.py::base_sha`, `tools/fabric/review_brief.py::not an ancestor`*

*Observed 2026-12-05 (fabric-coordinator)*
