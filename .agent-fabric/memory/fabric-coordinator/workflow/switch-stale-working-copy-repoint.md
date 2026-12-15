---
role: "fabric-coordinator"
class: workflow
topic: "switch-stale-working-copy-repoint"
description: "fabric-jobs switch fails with 'has no working copy that is a git checkout' when queued jobs name a deleted job copy; repoint them all at once"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1386a9f89ef82309
---

## fabric-jobs switch fails with 'has no working copy that is a git checkout' when queued jobs name a deleted job copy; repoint them all at once

On 2026-12-08, `fabric-jobs switch` failed one job at a time (j1360, j1361, then j1027) with "<job> has no working copy that is a git checkout (...): no branch can be chosen". The cause was that 66 open jobs had been added while standing in job copies that were later swept or deleted (the j1355 copy without -2, the j718 copy).

The fix is to run `fabric-jobs export`, pick every open job whose working_copy has no `.git`, and run `fabric-jobs project <id> agent-fabric --working-copy ~/projects/agent-fabric` for each. A job with no branch takes this without refusing.

Related: `done` takes only an active job (drop a queued one with `drop <id> "<why>"`). A REPLY id is not evidence for `done`; an AUTHORIZES job is `deliver`ed on the PR, and the sweep closes it when the PR merges.

*Observed 2026-12-08 (fabric-coordinator)*
