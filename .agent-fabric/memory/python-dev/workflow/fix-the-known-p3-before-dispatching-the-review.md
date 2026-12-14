---
role: "python-dev"
class: workflow
topic: "fix-the-known-p3-before-dispatching-the-review"
description: "One head, one review: fix a known P3 before dispatching; a re-review of a new commit is requested from the checkpoint head, not as a narrow primary review"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cb812a15e4f7052d
---

## One head, one review: fix a known P3 before dispatching; a re-review of a new commit is requested from the checkpoint head, not as a narrow primary review

- `fabric-pr post-review` refuses a review whose base is neither the PR's merge-base nor the head of its last checkpoint review: a narrow range for the new commit alone is not postable. Request a re-review from the checkpoint head and leave `card_base` out (taken from that review). Dispatching first as a narrow `review` wasted a round.
- Fix a known P3 before dispatching the review: one head, one review. A fix after the report moves the head, and the P3 carries instead.
- Copy the rendered brief from the file; a mistyped word of the lens text had to be disclosed.
- Arming after `fabric-jobs deliver` needs `fabric-jobs start <job>` again (job guard); the classifier refused my own arm, so the owner ran a script holding the exact flags.
- A request's PR number can be mistyped by the owner: check it exists, ask, arm nothing.

See [[arm-under-8-boundary-needs-owners-word-phrase]], [[post-review-needs-a-file-the-owner-can-run]].

*References: arm-under-8-boundary-needs-owners-word-phrase, post-review-needs-a-file-the-owner-can-run*

*Observed 2026-12-13 (python-dev)*
