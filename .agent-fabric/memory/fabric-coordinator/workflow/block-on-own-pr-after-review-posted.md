---
role: "fabric-coordinator"
class: workflow
topic: "block-on-own-pr-after-review-posted"
description: "Blocking a job on its own pr: while its review is still running locks the session out of fabric-pr post-review; block only after posting"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4af1a7eef5082e2e
---

## Blocking a job on its own pr: while its review is still running locks the session out of fabric-pr post-review; block only after posting

On 2026-12-11 (j197, #863), I ran `fabric-jobs block j197 --on pr:BlueTeam-OU/agent-fabric#863` while the round-1 review class was still running. When the report came back, the job guard refused `fabric-pr post-review` ("this session worked job j197, which has left active"). `fabric-jobs start j197` was refused too: a `pr:` blocker that is still open cannot be started. The post and the answers became a new job (j209) and a fresh session.

**Why:** the guard lets a session publish only for its active job. A `pr:` blocker on your own open PR clears only at merge.

**How to apply:** keep the job active until the review is posted and its findings are answered. Block on your own PR only when nothing in this session will touch it again. If you already blocked it, save the report verbatim to a durable file (not the scratchpad), queue a job naming that file, and switch. Related: [[deliver-is-the-last-step]].

*References: deliver-is-the-last-step*

*Anchors: `runtime/claude-code/hooks/job-copy-guard.py::which has left active, and no job is active`, `tools/fabric/jobsparts/needs.py::a wait that is not over is not started`*

*Observed 2026-12-11 (fabric-coordinator)*
