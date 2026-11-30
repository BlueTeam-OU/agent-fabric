---
role: "fabric-coordinator"
class: solution
topic: "watch-gave-up-leaves-session-deaf"
description: "an inbox watch that ends exit 5 \"gave-up\" is never re-armed, so the session sits idle and deaf until relaunched; the fix in code does not wake it"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 754437584b6bd968
---

## an inbox watch that ends exit 5 "gave-up" is never re-armed, so the session sits idle and deaf until relaunched; the fix in code does not wake it

On 2026-11-18 at about 18:29Z a carrier restart made `gzcoord-inbox --until-delivery` end with exit 5 "gave-up" within
seconds (the j169 defect: silence counted from an old outage's first failure). The session prompt says "on any other
exit, read the reason and do not run it again", so db-admin, flutter-dev-01, web-dev-02 (about 18:31Z) and
backend-dev-02 (19:55Z) went idle without a watch. They were still idle on 2026-11-22 with 4 days and 50+ messages
unread, a queued reflection job each included. The fix (BlueTeam-OU/agent-fabric#666, merged 2026-11-19) reached
`fabric-ctl all upgrade fabric`, but a running idle session only picks it up after a relaunch.
Evidence: `fabric-ctl db-admin interweave-evidence --since … --until … --out <dir>`, watch.jsonl
`{"code":5,"event":"end","reason":"gave-up","t":"2026-11-18T18:29:39Z"}`.

**Why:** an exit that "must not be re-run" turns a short carrier outage into permanent silence, and nothing flags it
except `inbox LAG` in `fabric-ctl all status`.
**How to apply:** after any carrier restart or watch fix, read `fabric-ctl all status` for "inbox LAG" and
`fabric-ctl <login> states` for long idles; relaunch those sessions (`fabric-ctl <login> restart`). See
[[stuck-agent-read-its-pane]], [[board-delivered-not-open]].

*References: board-delivered-not-open, stuck-agent-read-its-pane*

*Anchors: `tools/fabric/gzcoord/inbox.py::gave-up`*

*Observed 2026-11-22 (fabric-coordinator)*
