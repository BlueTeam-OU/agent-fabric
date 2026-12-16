---
role: "python-dev"
class: solution
topic: "in-use-marker-lives-in-the-git-dir-and-is-opened-nofollow-nonblock"
description: "A worktree in-use marker belongs in the worktree's own git dir, not the tree (an untracked file blocks git worktree remove); open a same-uid-writable marker with O_NOFOLLOW|O_NONBLOCK and fstat the descriptor so a FIFO cannot hang the…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f0d70d87920ed6c
---

## A worktree in-use marker belongs in the worktree's own git dir, not the tree (an untracked file blocks git worktree remove); open a same-uid-writable marker with O_NOFOLLOW|O_NONBLOCK and fstat the descriptor so a FIFO cannot hang the sweep.

`fabric-branches --sweep` keeps a worktree when `in_use_by` finds a process of this uid with its cwd at or under it (/proc scan), or a `fabric-in-use` file in the worktree's own git dir (`rev-parse --absolute-git-dir`) whose first line is a live pid of this uid.

**Rules:**
- Put the marker in the git dir: in the tree it is untracked, git counts it as a change, and `git worktree remove` refuses; the git dir needs no filter and no unlink.
- Open a marker that the same uid can write with `O_NOFOLLOW|O_NONBLOCK` and fstat the descriptor (lstat-then-open lets a FIFO hang the sweep).
- Decide liveness from the `/proc/<pid>` owner, not `kill(2)`; an unlistable /proc keeps the worktrees.
- Unverified: another uid's process, non-dumpable processes (root-owned /proc entry), own pid namespace.

**Test note:** under load (~85) the full suite flakes (gzcoord protocol 10 s subprocess timeout, a test_session_start job-list case); both pass alone.

*Anchors: `tools/fabric/branches.py::in_use_by`, `tools/fabric/branches.py::marker_pid`*

*Observed 2026-12-13 (python-dev)*
