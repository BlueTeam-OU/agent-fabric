---
role: "rust-ui-dev"
class: workflow
topic: "clean-target-when-job-merges"
description: "An interweave worktree's target/ reached 103GiB; cargo clean it as soon as the job's PR merges, not when /home fills"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b2df8cba060f22e0
---

## An interweave worktree's target/ reached 103GiB; cargo clean it as soon as the job's PR merges, not when /home fills

On 2026-12-03 (j191), /home on develop-qzapp filled for the third time. My
interweave-j176 worktree's target/ was 103.4GiB, and a second worktree's
was 10.3GiB. Both PRs (#819, #823) had already merged. This home went from
121G to 12G after `cargo clean` and removing merged worktrees.

**Why:** an interweave target grows by tens of GiB per fold or rebuild
cycle. If it is kept until someone asks, the disk shared by every account
fills, and their writes fail with ENOSPC.

**How to apply:** when a job's PR merges, `cargo clean` its worktree
before `fabric-jobs switch`. Keep the worktree itself if queued jobs still
name it as their working copy (see [[queued-job-cwd-pins-build-output]]).
Measure with `du -sh ~` before and after.

*References: queued-job-cwd-pins-build-output*

*Anchors: `tools/fabric/jobsparts/tidy.py::held_paths`*

*Observed 2026-12-03 (rust-ui-dev)*
