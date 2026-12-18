---
role: "fabric-coordinator"
class: solution
topic: "drain-clones-have-no-hooks"
description: "a clone outside projects/ gets core.hooksPath from fabric-jobs switch since #865 (ensure_hooks); older clones until their next switch"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 95286eb1d49bb057
---

## a clone outside projects/ gets core.hooksPath from fabric-jobs switch since #865 (ensure_hooks); older clones until their next switch

Bootstrap step 5 (`working_copy_hooks` in tools/fabric/bootstrap.py) wires core.hooksPath only for clones under
projects/. A clone made by hand elsewhere (the drain hygiene clones under the drain directory) has none, and a
linked worktree shares its clone's config, so fabric-jobs switch worktrees made from it commit with no
`Fabric-Role:` trailer and no ban checks; gzapp#1295 failed only in CI for this. On fabric-h2, 2026-12-11:
42 of 44 drain clones unset. The fix (choose() in tools/fabric/jobsparts/branching.py wires registered clones)
merged as #865 (`ensure_hooks` in tools/fabric/jobsparts/branching.py, 2026-12-11): every switch wires a
registered clone that has no value before it makes a worktree. A clone nobody has switched into since still has none.
On fabric-h2, 2026-12-12 (j180): 14 drain clones wired by calling ensure_hooks from a script (it must load jobsparts
as the `fabric_jobs` package, as jobs.py does). Read back with `git hook run commit-msg -- <msgfile>` in the gzapp
j136 worktree, which stamped Fabric-Role, while an unwired scratch repo stamped nothing (the control). That reads
the hook lookup without a commit, which the job guard refuses outside the job's working copy. Related:
[[missing-fabric-role-trailer-bootstrap]], [[drain-on-h2-needs-hygiene-checkouts]].

*References: drain-on-h2-needs-hygiene-checkouts, missing-fabric-role-trailer-bootstrap*

*Anchors: `tools/fabric/bootstrap.py::working_copy_hooks`, `tools/fabric/jobsparts/branching.py::def choose`*

*Observed 2026-12-10 (fabric-coordinator)*
