---
role: "python-dev"
class: workflow
topic: "boundary-file-pr-arms-only-on-authorizes-word"
description: "A PR touching a security-boundary file (arm.py, session.py, branches_op.py, agentd.py) arms under the work minimum only on the owner's or coordinator's word carried as AUTHORIZES in their reply, even for comment-only changes, and any head…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3c8cd65bfca175ce
---

## A PR touching a security-boundary file (arm.py, session.py, branches_op.py, agentd.py) arms under the work minimum only on the owner's or coordinator's word carried as AUTHORIZES in their reply, even for comment-only changes, and any head change voids the review.

Steps: review on the final head, then REQUEST the coordinator; their reply must carry `AUTHORIZES: <repo>#<n>@<sha>` in its header, then `fabric-pr arm N --authorization <reply id> --basis "..."`. An AUTHORIZES line in my own request grants nothing. An owner's plain word ("arm N when green") goes in `--basis`.

Comment-only PRs still need the review. Reviewer "risks" about unproven claims in a comment are worth fixing before posting (state what the repo records, not "never observed"); the fix changes the head, so re-review. Write the report to a file unedited (remove the harness indent); `post-review` bare, from the job worktree.

*Anchors: `tools/fabric/github/arm.py::CLEAN_STATUS_REFUSAL`*

*Observed 2026-12-13 (python-dev)*
