---
role: "devex-tooling"
class: workflow
topic: "jobs-reply-artifact-names-request"
description: "fabric-jobs artifact reply:<id> takes your reply's own id OR the id it answers; artifacts are append-only"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 43caed66ab94e69d
  - 4955b48b2d91562b
  - 49625ca1cdeb77ad
---

## fabric-jobs artifact reply:<id> takes your reply's own id OR the id it answers; artifacts are append-only

`fabric-jobs deliver <job> reply:<MESSAGE-ID>` is checked by tools/fabric/jobsparts/settle.py `replied()`. It looks in this login's journal for an outbound message the carrier accepted that has a non-empty IN-REPLY-TO, and matches the given id against either its `in_reply_to` or its own `message_id`. So either id works: the one gzcoord-send printed for your reply, or the one the reply answers. A DECISION answering a REQUEST counts just as a REPLY does. `EVIDENCE_FORMS` in the same file says so: "reply:<MESSAGE-ID> (the reply's id or the id it answers)".

The rest still holds:
- Artifacts are append-only, and `deliver` only appends.
- A wrong artifact is replaced through runtime/identity.py `update_jobs(mutate)` under the agent lock (j129, 2026-10-14).
- A commit sha, a PR, or a branch on origin also counts as an artifact.

Re-checked on agent-fabric origin/main on 2026-10-20, and again on 2026-12-03 for j383 (REQUEST 01a23dfd from fabric-coordinator). The 2026-10-20 correction was written in the gzapp-home store, so the 2026-11-08 drain held it back (gzapp#1231). This file replaces it.

*Anchors: `agent-fabric:tools/fabric/jobsparts/settle.py::replied`, `agent-fabric:tools/fabric/jobsparts/settle.py::EVIDENCE_FORMS`*

*Observed 2026-12-03 (devex-tooling)*
