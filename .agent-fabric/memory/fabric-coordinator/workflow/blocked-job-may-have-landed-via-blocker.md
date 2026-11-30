---
role: "fabric-coordinator"
class: workflow
topic: "blocked-job-may-have-landed-via-blocker"
description: "a job blocked on a peer's job may already be done by that job's merged PR — grep main for both job ids before starting work"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3cab06cbf380fb79
---

## a job blocked on a peer's job may already be done by that job's merged PR — grep main for both job ids before starting work

j682 (blocked on python-dev-01/j246) was fully implemented by BlueTeam-OU/agent-fabric#621, branch `…/j246-j682-…`, merged 2026-11-15; the job was never closed because a blocked job doesn't learn its blocker landed. On resuming a job with a `job:` blocker, run `git log origin/main --grep=<my jN>` and `--grep=<blocker jN>` first; close on the PR. Generated files that the fix changes (a project's INDEX.md) only update at that project's next drain — queue a check (j935), don't hand-edit. See [[deferred-finding-job-closed-by-another-pr]].

*References: deferred-finding-job-closed-by-another-pr*

*Anchors: `tools/fabric/assembler/index.py::_unlisted_here`*

*Observed 2026-11-17 (fabric-coordinator)*
