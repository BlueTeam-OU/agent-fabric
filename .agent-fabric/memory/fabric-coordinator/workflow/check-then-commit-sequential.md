---
role: "fabric-coordinator"
class: workflow
topic: "check-then-commit-sequential"
description: "Never send lint/tests and the commit as parallel tool calls: the commit lands whatever the check says (#643, 2026-11-17)"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b8ab7811ffaf5686
---

## Never send lint/tests and the commit as parallel tool calls: the commit lands whatever the check says (#643, 2026-11-17)

2026-11-17, #643. I sent the corpus lint and the commit-and-push as two tool calls in one response. They ran
together, the lint failed (a case path read as a citation of a missing file), and the commit was already pushed.
It took a follow-up review-fix commit to correct it. The commit hook only refuses a check that is chained into the
commit and masked by a pipe. It cannot see a check sent as a parallel call.

**How to apply:** run the check, read its exit code, then commit in a later response. A check and the commit it
gates are never sent in the same batch of tool calls.

*Observed 2026-11-17 (fabric-coordinator)*
