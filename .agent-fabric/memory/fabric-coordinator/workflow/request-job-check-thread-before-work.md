---
role: "fabric-coordinator"
class: workflow
topic: "request-job-check-thread-before-work"
description: "a queued request job may already be answered — read its thread and the requester's open jobs before doing anything"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapi.ge
    working_copy: gzapi.ge
derived_from:
  - 895b9b50e04c8767
---

## a queued request job may already be answered — read its thread and the requester's open jobs before doing anything

A request job can sit queued long after its request was answered: j753 (language-culture-ge's
"close my j157", REQUEST 01a1c6ea) came up on 2026-12-05 though REPLYs 01a1c6eb (clone) and
01a1d5bd (agent-fabric #556, branchless start) had gone out on 2026-11-10/13 and the general fix
j754 was done.

**Why:** answering again costs the requester a broadcast-like read and duplicates the thread.

**How to apply:** before working a request job, run `fabric-history --thread <id> --full` and,
for an acceptance stated on another account's job list, `fabric-ctl <login> jobs` — it lists
only open jobs (queued/active/delivered), so the job's absence there means it was closed.
If both show it settled, close yours with `fabric-jobs done <id> reply:<the last REPLY id>`
and send nothing new.

*Anchors: `agent-fabric:tools/fabric/jobsparts/needs.py`*

*Observed 2026-12-05 (fabric-coordinator)*
