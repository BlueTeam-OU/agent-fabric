---
role: "fabric-coordinator"
class: workflow
topic: "review-base-is-merge-base-after-main-merge"
description: "a full review's range base must be the PR's merge-base with main; after merging main into the branch, re-render the request or post-review refuses the report"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 197a364412a9848a
---

## a full review's range base must be the PR's merge-base with main; after merging main into the branch, re-render the request or post-review refuses the report

On #692 (2026-11-23), I merged origin/main into the branch to give one final head, then dispatched a full review with the old base, 2e645b42. `fabric-pr post-review` refused it: "base is neither the merge-base 18f267bc of PR #692 with main (a full review) nor the head of the PR's last checkpoint review". A 38-minute review was lost, and its findings F12–F14 had to be fixed and reviewed again.

**Why:** after the merge, the PR's merge-base moves to main's tip, and the gate counts a full review only from that base.

**How to apply:** after any merge of main, set the request's `range:` to `$(git merge-base HEAD origin/main)..HEAD` before `fabric-review brief`. Merge main BEFORE the review round, never between the review and posting it.

A second trap from the same day: a re-review (`fabric-review next --pr`) needs a full review with every path read. A reviewer that marks paths "not read", for example because the tests diff was over the 100 KB tool cap, gives no base for a re-review. Brief the per-file size as a fact so the reviewer reads each file by path. See [[move-into-subdir-shims-dont-serve-git]].

*References: move-into-subdir-shims-dont-serve-git*

*Anchors: `tools/fabric/github/post_review.py::merge-base`*

*Observed 2026-11-23 (fabric-coordinator)*
