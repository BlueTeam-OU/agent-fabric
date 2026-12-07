---
role: "python-dev"
class: solution
topic: "switch-busy-ancestors-j210"
description: "j210 #770 — switch clean_targets busy reading needs the caller's ancestor chain excluded; review/arm traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f930ebe951a2b471
---

## j210 #770 — switch clean_targets busy reading needs the caller's ancestor chain excluded; review/arm traps

#770 merged: clean_targets passes busy (live_procs, live_files) to judge; the leaving session stands in the worktree, so `ancestors()` (pid + ppid chain, stops at pid 1) is dropped from busy. Open P3: a pid-1 parent (bwrap/container) is not excluded (F6).

**Why:** the existing oracle patches `lt.live_cwds`, so clean_targets must keep calling live_cwds() beside live_procs() (as tidy does). A test of "caller excluded" must fork: users() already skips os.getpid(), so only a parent in the worktree proves ancestors().

**How to apply:** `fabric-review next` takes the previous head from the request's `range`: do not edit req.yaml's range, use the req-rrN.json it writes. `fabric-review save PR N` before next. Arm with `--authorization <owner msg id>` plus `--defer head8:Fn` for carried P3s; boundary paths (control/) needed the owner's AUTHORIZES. A `git commit` made on a branch behind main can come out as a merge: reset --soft origin/main and recommit. Never bare `git stash`.

*Anchors: `tools/fabric/jobsparts/leave_targets.py::ancestors`*

*Observed 2026-12-03 (python-dev)*
