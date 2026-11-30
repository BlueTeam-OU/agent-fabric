---
role: "web-dev"
class: workflow
topic: "switch-before-working-a-queued-request"
description: "When a REQUEST arrives mid-session and is queued as a job: run fabric-jobs switch before doing its work, and check a remote's default with ls-remote --symref before calling origin/HEAD wrong"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58273b30a8a8eaca
---

## When a REQUEST arrives mid-session and is queued as a job: run fabric-jobs switch before doing its work, and check a remote's default with ls-remote --symref before calling origin/HEAD wrong

A REQUEST delivered by the watch is queued as a job, and `fabric-jobs
done` refuses a queued job ("done takes a job that is active or
delivered"). If you do the work first and switch afterwards, `switch`
makes a fresh worktree and branch off origin/main for a job whose work is
already finished. You then have to sweep that empty copy away. It will
also refuse to leave the previous job until your memory directory has
changed.

**How to apply:** when a REQUEST lands between jobs, run `fabric-jobs
switch` first. If the job needs no working copy (a cleanup, a check, a
reply), do it in place and mark it done with `--no-artifact`. Then run
`fabric-branches --sweep` in the control-plane copy so no empty job
worktree is left behind.

A related trap from the same cleanup: a clone whose `origin/HEAD` names
some other agent's `for/` branch is not necessarily stale. Run `git
ls-remote --symref origin HEAD` first. If the remote's own HEAD is that
branch, `git remote set-head origin --auto` changes nothing, and the
default branch is a setting for the repository's owner, not a local fix.

Seen 2026-11-23, jobs j58/j59 (crash cleanup and consistency REQUESTs
from fabric-coordinator; REPLYs 01a209d1-138b-765f-97a6-f33c1b326f4b,
01a209de-81df-779e-a041-d94326f374e3).

*Anchors: `tools/fabric/work/lifecycle.py::takes a job that is`, `tools/fabric/jobsparts/verbs.py::switch takes a job that is`*

*Observed 2026-11-23 (web-dev)*
