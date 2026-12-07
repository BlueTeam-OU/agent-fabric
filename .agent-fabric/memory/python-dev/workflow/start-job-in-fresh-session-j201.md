---
role: "python-dev"
class: workflow
topic: "start-job-in-fresh-session-j201"
description: "when a REQUEST arrives after a job's PR merged in the same session: do not `fabric-jobs start` it there; the job records the landed branch and the commit hook blocks"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 38e7e3b10e8cbd5b
---

## when a REQUEST arrives after a job's PR merged in the same session: do not `fabric-jobs start` it there; the job records the landed branch and the commit hook blocks

After j200's PR merged, a new REQUEST (j201) arrived in the same session. `fabric-jobs start j201` recorded the *current* branch (j199's, already merged), the PreToolUse hook then refused `git commit` ("a session that worked a job may not start another", ADR-037 rule 3), and `fabric-jobs switch j201` refused because the recorded branch had landed. `drop` needs the REQUEST answered first (a REPLY naming it), and a dropped job keeps the message id, so `add --request <id>` says "already j201 (dropped)".

**Why:** the hook fires on commit/publish, after work was already done in the copy.
**How to apply:** on a new REQUEST in a session that already finished a job, answer it with a REPLY, leave the job `queued` (never `start`), write a memory, then `fabric-jobs switch` and run the `fabric-fresh` it prints; do no edits first. If edits were made, save the diff outside the scratchpad (swept with the session) and name the path in the job.

*Anchors: `tools/fabric/jobs.py::switch`*

*Observed 2026-12-01 (python-dev)*
