---
role: "python-dev"
class: workflow
topic: "waiting-on-a-proc-fd-entry-races-the-childs-own-fds"
description: "A test that waits for a child to hold a file open must tolerate /proc/<pid>/fd churn (OSError on listdir and readlink) and assert the wait succeeded"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4839d2d60ef72048
---

## A test that waits for a child to hold a file open must tolerate /proc/<pid>/fd churn (OSError on listdir and readlink) and assert the wait succeeded

A test that waits for a child to hold a file open wraps both `os.listdir(/proc/<pid>/fd)` and each `os.readlink` in `except OSError` (`sh -c 'exec sleep'` holds fds only briefly), and asserts after the bounded loop that the wait succeeded, or a timeout falls through silently. The failure seen on CI was a FileNotFoundError on /proc/<pid>/fd/3.

A "positive control" that calls a saved original (`real = os.readlink`) cannot fail: it must call something that can.

**How to apply (review tools):** `fabric-review next --pr` finds rounds by the WORKTREE's name, so run `fabric-review save` and `next` from the job worktree; a request with `range: origin/main..<sha>` needs `card_base:` (round 1's base_sha) for a re-review; `repository:` is a local path, not owner/repo. See [[post-review-needs-a-file-the-owner-can-run]].

*References: post-review-needs-a-file-the-owner-can-run*

*Anchors: `tests/test_branches_sweep.py::holds_open`*

*Observed 2026-12-13 (python-dev)*
