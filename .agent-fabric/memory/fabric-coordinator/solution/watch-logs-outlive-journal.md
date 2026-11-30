---
role: "fabric-coordinator"
class: solution
topic: "watch-logs-outlive-journal"
description: "to date or scope a fleet inbox outage, read every account's watch log with fabric-ctl all interweave-evidence; the host journal keeps ~19 h and no group membership brings back older"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 775e32b28626b2a9
---

## to date or scope a fleet inbox outage, read every account's watch log with fabric-ctl all interweave-evidence; the host journal keeps ~19 h and no group membership brings back older

develop-qzapp's system journal is 1.7 GB, rotating a 56 MB file every ~74 min: about 19 hours, and every user journal file ends later than the oldest system one (read 2026-11-22). A request for "journal access" to a window older than that recovers nothing.

`fabric-ctl all interweave-evidence --since T --until T --out <dir>` returns each account's `gzcoord-watch.jsonl` lines: `start`, and `end` with code and reason (`gave-up` code 5, `quiet`, `delivery`, `session-ended`). A watch killed outright (harness reap, SIGKILL) writes no `end`: a `start` with no `end` past its deadline is a killed watch. Grep the `end` lines for code 5 across the fleet before trusting an incident's date. j1015's "11-20 22:30" had no give-up at all; the real waves were 11-15 and 11-18 (BlueTeam-OU/agent-fabric#689, docs/live-checks/2026-11-22-carrier-give-up-waves-and-idle-deafness.md).

Outbound messages of my own (`fabric-history --since/--until --json`) date what I did, e.g. the upgrades that restarted the carriers. Related: [[harness-reap-idle-watch-declines-rearm]].

*References: harness-reap-idle-watch-declines-rearm*

*Anchors: `tools/fabric/gzcoord/inbox.py::gzcoord-watch.jsonl`*

*Observed 2026-11-22 (fabric-coordinator)*
