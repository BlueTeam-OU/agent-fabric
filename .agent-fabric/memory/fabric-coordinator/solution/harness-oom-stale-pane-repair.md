---
role: "fabric-coordinator"
class: solution
topic: "harness-oom-stale-pane-repair"
description: "an agent's harness won't start after an OOM kill ('pane not found' loop, then 'Start request repeated too quickly') — the saved FleetDeck session names a dead pane; repair and why"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58244035a70d3057
---

## an agent's harness won't start after an OOM kill ('pane not found' loop, then 'Start request repeated too quickly') — the saved FleetDeck session names a dead pane; repair and why

2026-12-08, rust-ui-dev-01: a host-wide OOM at 11:18 killed a rustc in its
harness cgroup; systemd failed the whole unit (result oom-kill, session gone).
Every restart then failed: the server restores
`~/.config/agent-fabric-fleetdeck/sessions/harness/session.json`, whose pane
`harness_pane.py ensure` asks about gets `pane_not_found`, exit 1, until
StartLimitBurst (5 in 300 s). `fabric-ctl <login> harness-start` then says only
`systemctl --user start exit 1: no output`.

Diagnose: `sudo journalctl _UID=<uid>` (owner authorized it this time; auto
mode refuses it otherwise) and `journalctl -k` for the OOM line.
Repair (owner's yes): as the login, move session.json aside, `systemctl --user
reset-failed agent-fabric-harness.service` (XDG_RUNTIME_DIR=/run/user/<uid>),
then `fabric-ctl <login> harness-start`; a fresh pane opens and the launcher
starts a session in about a minute.

Fixes queued: j1360 (ensure handles a dead restored pane), j1361
(OOMPolicy=continue), j1362 (build memory bound), j1363 (presence missed
ux-designer-01). Related: [[stuck-agent-read-its-pane]].

*References: stuck-agent-read-its-pane*

*Observed 2026-12-08 (fabric-coordinator)*
