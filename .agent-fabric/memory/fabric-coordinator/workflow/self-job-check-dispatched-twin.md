---
role: "fabric-coordinator"
class: workflow
topic: "self-job-check-dispatched-twin"
description: "before doing a self-sourced job, grep my queue for a REQUEST/reply from a contributor already delivering the same item"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e7a392cf5f6ec752
---

## before doing a self-sourced job, grep my queue for a REQUEST/reply from a contributor already delivering the same item

j879 (W1 read-back of #573) was a self job from 11-14; j918 later dispatched the same item to python-dev-03, whose finished files sat in my queue as j933 (REPLY 01a1eab6, files in /var/tmp because docs/ is outside its entry). I wrote my own half from the 11-15 drill before seeing it. The two halves complemented (probe: once-only where copies meet; drill: carrier-first order), so both were filed on #645 — but it was luck.

**Why:** I dispatch my own lane's items to contributors and then forget my older self job for the same thing.
**How to apply:** at a job's start, `fabric-jobs list --json` and grep for the job's W-number/topic across queued replies before writing anything; a contributor's delivered file is folded first, mine only fills what it states it lacks.

*Anchors: `tools/fabric/jobs.py`*

*Observed 2026-11-18 (fabric-coordinator)*
