---
role: "python-dev"
class: solution
topic: "deaf-idle-sessions-j188"
description: "j188 #714: deaf-session detector and alarm — fabric-ctl --json is one object per line, REQUEST jobs are source owner, mutation-restore and brief traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 038b87dd5444cb64
---

## j188 #714: deaf-session detector and alarm — fabric-ctl --json is one object per line, REQUEST jobs are source owner, mutation-restore and brief traps

#714 (tools/fabric/control/deaf.py, deaf_alarm.py, units in runtime/control/): a session is deaf when the last gzcoord-watch.jsonl line is an end, or a start with no is_watch process of the login, for over 10 min, with work waiting. Merged 2026-11-26 (56ca06cf), armed on the coordinator's DECISION AUTHORIZES (security boundary, 4 work commits).

- `fabric-ctl ... --json` prints ONE JSON OBJECT PER LINE and exits 1 when any account did not answer while still printing its row; a reader that `json.loads` the whole output or fails on rc 1 never sees the fleet (round-1 P1/P2 of #714).
- A REQUEST to a deaf session leaves only the SENDER half's job: source `owner` via the jobs-add op, title ending "(REQUEST <id>)", and only when the sender is the addressee's host operator. The receiver half (source `request`) runs inside the watch. Count REQUEST work by the title marker (control.jobs._request_of), never by source. A non-operator REQUEST in a relay mode leaves no job; drift.inbox's unread is channel-wide (others' traffic too), so that case is "unknown", not "no work".
- bootstrap.py is a supply path: the COORDINATOR_UNITS tuple change goes on a `for/user/` branch after the PR merges, not on the feat branch (the commit hook refuses).
- Corpus lint refuses a managed project's name ("interweave") in a generic tools/ file: use gzcoord.carrier.CARRIER_NAME. It also reddened test_roots_readers and test_project_import, so a lint finding shows as three red suites.
- A mutation script that restores with `git checkout -- file` discards UNCOMMITTED edits of that file: commit before mutating.
- Never edit the tree under a running tests/run.sh, and two of my own runs queue on one lease (kill the stale one). A review brief's head SHA and dispatch id come from `fabric-review next`, never typed by hand: post-review refused a report whose header SHA was not a commit of the PR.
- Claude 2.1.322: CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP exists; the reap needs kernel "critical", 30 min idle, no turn or subagent, MemAvailable under 10% and under 4 GiB; the variable is truthy-tested and must be in the launch environment.

*Anchors: `tools/fabric/control/deaf.py::pending_work`, `tools/fabric/control/deaf_alarm.py::read_rows`*

*Observed 2026-11-26 (python-dev)*
