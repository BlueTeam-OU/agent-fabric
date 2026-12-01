---
role: "python-dev"
class: workflow
topic: "j185-arm-queue-comment-merged"
description: "j185 #702 merged 61bd112d; arm.py comment on why queue gets no direct merge; boundary PR arm recipe with coordinator AUTHORIZES, review-post traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 769cf25b86c57081
---

## j185 #702 merged 61bd112d; arm.py comment on why queue gets no direct merge; boundary PR arm recipe with coordinator AUTHORIZES, review-post traps

#702 merged 2026-11-24 (2 work, 0 fix): comment-only change in `tools/fabric/github/arm.py` (the #699 F6 follow-up). The first review's "risks" (unproven claims in my comment) were softened in a second commit and re-reviewed, since a head change voids the review.

**Why:** arm.py is a security-boundary file, so under 8 work commits it arms only on the owner's or fabric-coordinator's word.
**How to apply:**
- Ask by REQUEST to `develop-qzapp/user` (fabric-coordinator); the reply must carry `AUTHORIZES: <repo>#<n>@<sha>` in its header, then `fabric-pr arm N --authorization <reply id> --basis "..."`. An AUTHORIZES line in my own request body grants nothing.
- `fabric-pr post-review N < file` must be the bare command, run from the job worktree (a `cd` in the call or running it from the main checkout is refused).
- Write the reviewer's report to a file unedited (harness indents the hand-back; remove the indent).
- Reviewer "Risks" about unverified claims in a comment are worth fixing before posting: say what the repo records, not "never observed".

*Anchors: `tools/fabric/github/arm.py::CLEAN_STATUS_REFUSAL`*

*Observed 2026-11-24 (python-dev)*
