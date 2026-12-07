---
role: "python-dev"
class: workflow
topic: "j200-already-done-stale-job"
description: j200 (j192 reads/actions record) was already done by an earlier session; check the thread before redoing a queued job
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d0f5eca7c30c1cfb
---

## j200 (j192 reads/actions record) was already done by an earlier session; check the thread before redoing a queued job

j200 reopened 2026-12-02 19:22Z though its work was finished: announcements sent 14:09Z, record committed by the coordinator on its j1106 branch (4bb2fadfe), #759 merged (3e074746b). Closed with `fabric-jobs done j200 <PR>`.

**Why:** a job left "active" after its artifact landed makes the next session redo it.
**How to apply:** read `fabric-history --thread <request>` tail and origin refs before starting a job; if the artifact exists, close it and go to the next. See [[j192-gate3-read-back-merged]].

*References: j192-gate3-read-back-merged*

*Observed 2026-12-02 (python-dev)*
