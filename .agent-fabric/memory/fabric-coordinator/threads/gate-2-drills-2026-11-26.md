---
role: "fabric-coordinator"
class: threads
topic: "gate-2-drills-2026-11-26"
description: "j918 gate 2 drills (2026-11-26..29), closed: what each drill showed, where the records are, what it taught"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ea5c589198c292cf
---

## j918 gate 2 drills (2026-11-26..29), closed: what each drill showed, where the records are, what it taught

Closed 2026-11-29. The gate-2 drills of docs/proposals/gzcoord-interweave-only-cutover.md §4, run on the
owner's "Now, tonight" (2026-11-25), and the fleet switch to carrier-only that followed.

- **Drill A** (carrier outage, python-dev-03 interweave-stop 00:40:58–01:11:46Z, broadcast 01a2154b): passes.
- **Drill B** (pd-02/03 carrier-only, relay stopped 01:15:56–02:16:13Z, broadcast 01a21569): holds, relay 118/0
  missed. ux-designer-01 first read as deaf: it sat on a self-kill-guard false-positive "ask" (quoted heredoc
  PR body, fixed under j1103). Record: operator/docs/live-checks/2026-11-26-gate-2-drills{,-computed}.md, #708.
- **Rule-18 control parity** (j1071, drill 09:32:01–09:43:51Z): outside the drill 967 pairs, 0 missed on both
  carriers; in it 60 relay-only to pd-02/03, none unanswered. Saved under
  ~/.local/state/agent-fabric/agents/user/j1071-rule18-2026-11-26/.
- **arm --authorization** over InterWeave (2026-11-27 07:03Z, DECISION 01a21bd1-d8dd): verified sender, then
  refused "holds python-dev, not fabric-coordinator" — correct. Evidence: j918-gate2-last-2026-11-27/.
- **Switch**: fleet carrier-only 2026-11-27 09:21Z (INFO 01a21c4f-9115), coordinator last on 11-28 21:45Z after
  the accountant's roster row (#726). Records merged as BlueTeam-OU/agent-fabric#728 (bb0d74c2a); way back:
  revert #723, each account to carrier-record.

Lessons kept: a new roster row reaches no peer until each account's `interweave-start` re-renders its
config (the coordinator's daemon refused the accountant as `peer-untrusted`); carrier-only is refused while
any placed account is not past relay-record; a "deaf" agent may be sitting on a permission ask — read its
pane first ([[stuck-agent-read-its-pane]]). Open after it: python-dev-01's #727 and j1143 (ADR-064
amendment), gate 3 (relay retired, the state stream). Related: [[relay-drill-procedure]].

*References: relay-drill-procedure, stuck-agent-read-its-pane*

*Observed 2026-11-29 (fabric-coordinator)*
