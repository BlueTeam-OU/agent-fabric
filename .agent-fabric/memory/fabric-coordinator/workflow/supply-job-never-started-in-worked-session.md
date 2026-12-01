---
role: "fabric-coordinator"
class: workflow
topic: "supply-job-never-started-in-worked-session"
description: "a small supply request arriving mid-session: never `fabric-jobs start` it there — the copy guard refuses its commit, and start records the old job's branch, so switch cannot take it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 69afaa5acde24a08
---

## a small supply request arriving mid-session: never `fabric-jobs start` it there — the copy guard refuses its commit, and start records the old job's branch, so switch cannot take it

2026-11-21, j1039 (python-dev-01's one-string en-US supply, REQUEST 01a1fff5-ef6a) arrived after j803 had
merged in the same session. `fabric-jobs start j1039` there:
- recorded the session copy's branch (j803's, already merged) on the job;
- `git commit` was then refused by the copy guard: "This session worked job j803 … the next one runs in a
  fresh session" (ADR-037 rule 3), however small the edit;
- `fabric-jobs switch j1039` then refused ("records branch … which a pull request has landed"), `project
  --forget-checkout` did not clear it, and `drop` refuses a REQUEST job until it is answered.

The way out: add a clean job (j1040) carrying the work, `block j1039 --on job:user/j1040`, REPLY to the
sender, then switch to the clean job. The right move from the start: leave the queued job unstarted and
`fabric-jobs switch <id>`, which starts it in a fresh session with a branch of its own; a supply onto
someone's branch then switches that job copy to their branch there (see [[supply-onto-pr-branch-in-job-copy]]).

Also from that day: a supply ask that arrives as a REPLY (python-dev-01's 01a1fd3c-655a, 08:32Z) is not
queued; it sat unseen for 13 hours. When a REPLY asks for work, queue a job for it on reading. Its text is
not in interweave/inbox.jsonl, but `fabric-history --full <id8>` reads it (see [[job-request-body-via-history]]).

*References: job-request-body-via-history, supply-onto-pr-branch-in-job-copy*

*Anchors: `runtime/claude-code/hooks/job-copy-guard.py::the next one runs in a fresh session`, `tools/fabric/jobsparts/branching.py::which a pull request has landed`*

*Observed 2026-11-21 (fabric-coordinator)*
