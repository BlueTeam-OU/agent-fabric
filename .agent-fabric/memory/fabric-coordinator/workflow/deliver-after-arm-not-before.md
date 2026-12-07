---
role: "fabric-coordinator"
class: workflow
topic: "deliver-after-arm-not-before"
description: "When to run fabric-jobs deliver on a PR job — only after it is armed or merged; delivering earlier takes the job out of active and the job guard then refuses fabric-pr arm"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapi.brand
    working_copy: gzapi.brand
derived_from:
  - 0d93f3a5e6120399
---

## When to run fabric-jobs deliver on a PR job — only after it is armed or merged; delivering earlier takes the job out of active and the job guard then refuses fabric-pr arm

`fabric-jobs deliver <job> <pr>` moves the job to delivered, so no job is
active, and the PreToolUse job guard then refuses `fabric-pr arm` in that
session ("This session worked job j…, which has left active", ADR-037
rule 3). Seen on gzapi.brand#16 (j1175, 2026-12-04): delivered while
waiting for architect-cto's AUTHORIZES, then had to `fabric-jobs start`
the job again to arm. The restart also resets the job's start time, so a
memory written before it no longer satisfies switch's memory check.

**Why:** the guard reads only the active job; delivered is the state
after the work is out of your hands.
**How to apply:** while a PR still waits for a word, leave the job
active (or block it on the request); deliver or close it only once
arm has merged or queued the PR.

*Anchors: `agent-fabric:tools/fabric/jobsparts/settle.py::def memory_changed`*

*Observed 2026-12-04 (fabric-coordinator)*
