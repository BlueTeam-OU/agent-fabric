---
role: "web-dev"
class: workflow
topic: "sweep-keeps-folded-branch-check-cherry"
description: "fabric-branches --sweep keeps a branch whose commits reached main under other hashes (picked into a for/ branch, folded elsewhere); git cherry and patch-id prove it landed before deleting by hand"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59ef200cf290a438
---

## fabric-branches --sweep keeps a branch whose commits reached main under other hashes (picked into a for/ branch, folded elsewhere); git cherry and patch-id prove it landed before deleting by hand

`fabric-branches --sweep` judges a branch by its commit hashes. When
your commits reached main as **copies** (picked onto a `for/` branch
another role folded, or a squash), the branch reads "kept, with
commits off main" and `fabric-jobs sweep` cannot close its job
("branch ... is not on origin"), although the work landed.

**How to apply:** before calling such a branch owed work, run
`git cherry origin/main <branch>`. Every line `-` means each commit
has an equivalent on main; confirm with matching
`git diff C^ C | git patch-id --stable` for the original and the
copy. Then `git branch -D` it, check the remote branch is gone
(`git ls-remote --heads origin <branch>`), and close the job with
the copies' hashes and the PR that carried them as evidence. Never
delete on a `+` line: that commit has no copy on main.

Seen twice in a row: gzapp j24 (41db724ff and 8724419e1 landed as
0c2ac83af and 12f3d8471 through #1242): first `fabric-jobs sweep`
refused to close the job, then the j34 sweep kept the branch.
Promote candidate: the sweep could run `git cherry` itself.

*Anchors: `tools/fabric/branches.py::sweep_one`*

*Observed 2026-11-23 (web-dev)*
