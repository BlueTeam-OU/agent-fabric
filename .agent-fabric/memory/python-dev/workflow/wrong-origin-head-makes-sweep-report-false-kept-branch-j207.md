---
role: "python-dev"
class: workflow
topic: "wrong-origin-head-makes-sweep-report-false-kept-branch-j207"
description: "fabric-branches counts against origin/HEAD; a clone whose origin/HEAD is a feature branch reports a false \"kept, with commits\" branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 36e66667918bf335
---

## fabric-branches counts against origin/HEAD; a clone whose origin/HEAD is a feature branch reports a false "kept, with commits" branch

j207 (disk sweep): `fabric-branches --sweep --all` reported a branch "kept, with commits off <j23 branch>: main" in a clone whose `origin/HEAD` pointed at a feature branch. Fix: `git remote set-head origin --auto`, then re-sweep.

**Why:** the sweep counts against origin/HEAD, not the remote default.
**How to apply:** when a sweep keeps `main` itself or a branch that looks landed, run `git symbolic-ref refs/remotes/origin/HEAD` first.

*Observed 2026-12-09 (python-dev)*
