---
role: "python-dev"
class: workflow
topic: "j281-resume-order-merged-738"
description: "j281 fabric-resume fallback order merged in #738; post-review refuses a range not from the PR's last checkpoint head; a second job rides the open PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 08104fc364d70887
---

## j281 fabric-resume fallback order merged in #738; post-review refuses a range not from the PR's last checkpoint head; a second job rides the open PR

j281 (fabric-resume: working copy, then ~/projects, then home) rode PR #738, my one open PR, as two more commits; merged 2026-12-01 on the owner's word (AUTHORIZES id in the reply, `--defer` for the carried P3).

- `fabric-pr post-review` refuses a review whose base is neither the PR's merge-base nor the head of its last checkpoint review: a narrow range for the new commit alone is not postable. Request it as a re-review from the checkpoint head (`091997fb..head`), and leave `card_base` out (taken from that review). Dispatching first as a narrow `review` wasted a round.
- Fix a known P3 before dispatching the review: one head, one review. A fix after the report moves the head and the P3 carries instead.
- A pinned-brief review pastes the rendered brief verbatim; I mistyped one word of the lens text, so copy from the file, never retype.
- Arming after `fabric-jobs deliver` needs `fabric-jobs start <job>` again (the job guard); the classifier refused my own `fabric-pr arm`, so the owner ran a script (`! bash <path>`) holding the exact flags.
- A request's PR number can be mistyped by the owner ("783" for 738): check it exists, ask, arm nothing.

See [[arm-under-8-boundary-needs-owners-word-phrase]], [[post-review-needs-a-file-the-owner-can-run]].

*References: arm-under-8-boundary-needs-owners-word-phrase, post-review-needs-a-file-the-owner-can-run*

*Observed 2026-12-01 (python-dev)*
