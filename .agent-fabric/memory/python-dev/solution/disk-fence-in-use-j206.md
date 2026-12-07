---
role: "python-dev"
class: solution
topic: "disk-fence-in-use-j206"
description: "j206 #761 — tidy keeps targets in use (cwd in nearest checkout, open fds/exe, own pid ignored); disk_low state flag + disk_alarm; bootstrap.py is a supply path"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 52892ac806fbbac3
---

## j206 #761 — tidy keeps targets in use (cwd in nearest checkout, open fds/exe, own pid ignored); disk_low state flag + disk_alarm; bootstrap.py is a supply path

tidy's judge only looked for a cwd inside `target/`; a build stands at its crate and holds files open, so the fix is `leave_targets.users()` (nearest `.git` ancestor checkout holds cwd matches; fds and exe under the target; own pid skipped) wired only from tidy via `judge(busy=...)`, never from switch. Disk alarm: `control/space.py` (statvfs f_bavail, <10% exact integer), optional boolean `disk_low` in the state record (protocol.py ENVELOPE_KEYS + the frozen-keys test's `added`), `disk_alarm.py` reads `fabric-ctl all state --json` and reuses deaf_alarm's send (`message=` callback, `read_rows(op=)`).
**Why it cost time:** `tools/fabric/bootstrap.py` is in the python-dev `supplies` list — a commit on the feat branch is refused; deliver on `for/<holder>/…` (made in the job copy: checkout -b, apply, commit, checkout back; the guard refuses a second worktree). Run the new test's source with the unit files committed before the bootstrap suite (it copies tracked files). A mutation script that `git checkout -- file` also reverts uncommitted edits to that file: commit first. Full tests/run.sh here: flakes under load (inbox_pipe_guard, post_review_shape_guard time bounds) and test_drift (reads session token) — the latter red on untouched main too.
**How to apply:** pre-existing and carried: `tidy.standing()` still counts tidy's own pid (timer WorkingDirectory clone). Arming #761 needs a coordinator holder's `AUTHORIZES: BlueTeam-OU/agent-fabric#761@<head>` (3 work, security boundary). Job j207 holds the arm.

*Anchors: `tools/fabric/jobsparts/leave_targets.py::users`, `tools/fabric/control/space.py`, `tools/fabric/control/disk_alarm.py`*

*Observed 2026-12-02 (python-dev)*
