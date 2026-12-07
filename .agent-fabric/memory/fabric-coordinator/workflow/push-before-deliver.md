---
role: "fabric-coordinator"
class: workflow
topic: "push-before-deliver"
description: "fabric-jobs deliver before git push leaves no active job, and the push guard then refuses the push"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f1924f77eda6762d
---

## fabric-jobs deliver before git push leaves no active job, and the push guard then refuses the push

Push the commit before you run `fabric-jobs deliver`. After `deliver`, no job is active, and the PreToolUse guard refuses `git push` from a session that has worked a job (ADR-037 rule 3). It tells you to switch, which would carry the unpushed commit into the next session. Recovery: `fabric-jobs start <id>`, push, `deliver` again. Note that the switch's "memory changed" check then counts only from the restart. This happened in j33 on 2026-12-04, pushing 941cebd2c to #778.

**Why:** the artifact a delivery names must already be on the remote. The guard reads delivery as the end of the session's work.
**How to apply:** finish in this order: commit, push, deliver, switch. Related: [[close-job-when-reply-is-the-acceptance]].

*References: close-job-when-reply-is-the-acceptance*

*Anchors: `docs/adr/ADR-037-each-agent-keeps-a-job-list.md::fresh`*

*Observed 2026-12-04 (fabric-coordinator)*
