---
role: "fabric-coordinator"
class: workflow
topic: "fresh-session-fence-blocks-next-request"
description: "a REQUEST that arrives after a job closes can't be committed in that session, however small; how to hand it to the fresh one fast"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a5a90f1ea9b04338
---

## a REQUEST that arrives after a job closes can't be committed in that session, however small; how to hand it to the fresh one fast

Once a session has worked a job and closed it, the PreToolUse Bash fence refuses
`git commit`/`git push` for anything else, even a one-line supply onto another
agent's red PR (2026-12-07, j1345 after j897; ADR-037 rule 3).
**Why:** every job runs in a fresh session; the fence holds it, not only prose.
**How to apply:** don't start the edit in the old session. If `fabric-jobs switch`
already chose a different job: `fabric-jobs prio <id> high`, `fabric-jobs pause
<chosen> "<why>"`, then `fabric-jobs switch <id>`; first send the REQUEST's sender a
REPLY saying it's taken (switch refuses while a REPLY-EXPECTED is unanswered),
then run the printed `fabric-fresh`. See [[switch-prefers-begun-branch-over-high]].

*References: switch-prefers-begun-branch-over-high*

*Anchors: `runtime/claude-code/hooks/job-copy-guard.py::has left active, and no job is active`*

*Observed 2026-12-07 (fabric-coordinator)*
