---
role: "fabric-coordinator"
class: workflow
topic: "batch-request-reply-per-landing"
description: "The 30-job batch REQUEST 01a24d81 from develop-qzapp/user is answered one REPLY per landed merge, not per commit"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c3778f7d3c3687eb
---

## The 30-job batch REQUEST 01a24d81 from develop-qzapp/user is answered one REPLY per landed merge, not per commit

The moved-jobs REQUEST (01a24d81, [[coordinator-jobs-moved-to-h2]]) is answered in its thread with one REPLY,
REPLY-EXPECTED no, each time a PR carrying some of its jobs merges, naming the jobs and the PR with its counts
(precedent: REPLY 01a267b7 for InterWeave #892). A job that is only a commit on an open PR (j77 on agent-fabric #871)
waits for that merge's reply.

**Why:** the requester carries 30 jobs; a message per commit is chatter, and "landed" is the claim they can verify.
**How to apply:** after a merge, list the batch's jobs on it (`git log` for their j-tags) and send one REPLY to the thread.

*References: coordinator-jobs-moved-to-h2*

*Observed 2026-12-12 (fabric-coordinator)*
