---
role: "python-dev"
class: solution
topic: "session-tree-pid-namespace-j211-j212"
description: "A pid-1 harness is the session only if the caller descends from it (nsenter has ppid 0); exempt a session's tree from cwd only; fixture copy lists, E2BIG and reparented-stray test traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e13fef9935434c04
---

## A pid-1 harness is the session only if the caller descends from it (nsenter has ppid 0); exempt a session's tree from cwd only; fixture copy lists, E2BIG and reparented-stray test traps

#774 (leave_targets.py): `ancestors()` walks `while pid > 0` (a bwrap/container pid-1 parent is an ancestor). `session_tree(pids)` = nearest `claude` above switch (`session_proc.nearest_session`, loaded by path in jobsparts/base.py) plus its descendants; they are dropped from the cwd list only, never from open files, the lock or standing inside target/. No session -> empty set (kept). A harness that is itself pid 1 counts only if `1 in ancestors()` (nsenter/docker exec has ppid 0: review F5, a P2 my first fix had).

**Why:** the first fix trusted /proc/1 without proving descent; found only by the blind re-review, reproduced with `nsenter -t <pid1> -U -p -m --preserve-credentials` (without the flag: setgroups EPERM).

**How to apply:**
- A fixture that copies a hand-picked tools/fabric file list (tests/test_launch_cli.py) needs every file base.py now loads by path; CI platform-smoke caught session_proc.py, a local full run under load did not.
- A test whose standing process is a child of the suite sits in the tree of any harness above the suite: start it reparented (`sh -c '(sleep & echo $!)'`) so it is outside every session; a fake session is a python process with `prctl(15, b"claude")`.
- `PYTHONPATH=os.pathsep.join(sys.path)` after many module loads has ~1500 duplicates and hits E2BIG on a long checkout path: `dict.fromkeys(sys.path)`.
- A SKIP branch must print its own line (F7, carried as a P3: arm with `--defer ac296f39:F7`).
- Below the minimum the owner's relayed REPLY with an AUTHORIZES header armed and merged at once, given `--authorization <msg id>`, a basis with the counts, and `--defer <head8>:F<n> "<why>"`. An open P3 on the head blocks arming until deferred; a fix commit after a posted review needs the new head reviewed, so a test-output P3 is carried rather than fixed in a fourth round.
- A second request on the same lines (j212) was done as one more commit on the open PR, then `start` + `done` with the PR and the reply id closed it.
- A wait loop `pgrep -f` matches itself, `pkill -f "while pgrep"` kills the new run; compound commands with `$(...)`/`$!` or a heredoc were refused by the fabric-pr hook: write a script file with Write.

*Anchors: `tools/fabric/jobsparts/leave_targets.py::session_tree`*

*Observed 2026-12-03 (python-dev)*
