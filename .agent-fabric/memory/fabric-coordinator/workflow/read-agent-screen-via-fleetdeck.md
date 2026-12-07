---
role: "fabric-coordinator"
class: workflow
topic: "read-agent-screen-via-fleetdeck"
description: "Owner says 'look at <agent>'s screen': read its Fleet Deck pane myself, never answer that I cannot see it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - a3238381fec7cae7
---

## Owner says 'look at <agent>'s screen': read its Fleet Deck pane myself, never answer that I cannot see it

The owner's Fleet Deck runs under my own login, so I can read any account's pane:
`agent-fabric-fleetdeck pane list` (JSON; match `tokens.account` to the login, label `harness`), then
`agent-fabric-fleetdeck pane read --source visible <pane_id>` into a scratchpad file, read its tail.

**Why:** 2026-12-01 I twice told the owner I could not see the accountant's screen; the owner corrected me
("you do always screen capture, look better"). The pane showed an unsent draft and a step run as the wrong login.

**How to apply:** when asked about an agent's screen, or before diagnosing a session the owner is looking at,
read the pane first; confirm what it shows with fabric-ctl (keys, status, states) before acting on it.

*Observed 2026-12-01 (fabric-coordinator)*
