---
role: "fabric-coordinator"
class: solution
topic: "deck-state-lags-control-plane"
description: "Reading a deck pane's state against fabric-ctl states — the deck follows ~50 s late and logs only on a change of word"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric-fleetdeck"
    working_copy: herdr
derived_from:
  - a289dff62ce7dc08
---

## Reading a deck pane's state against fabric-ctl states — the deck follows ~50 s late and logs only on a change of word

When checking a deck pane's state against `fabric-ctl <login> states`, the deck lags the
control plane by about a minute: on 2026-12-06 operator-fabric-h2 went idle at 22:49:53Z
in states and the deck logged `idle` at 22:50:46Z, with the pane still showing `working`
in between. One read in the same minute is therefore not a mismatch; read again after
~90 s. deck.log (`~/.local/state/fabric-deck/deck.log`, stamps in +01:00) writes a line
only when the shown word changes (fabric_deck.py `_show`). In herdr, `done` is the word
for an idle state not yet seen, and the deck clears display_agent on idle.

The harness tab that moved to another workspace (wN to wP) is now followed:
BlueTeam-OU/agent-fabric-fleetdeck#66 (j1262 closed on that). Fleet-wide stale flapping
(754 stale lines over 31 accounts in 24 h) is a separate open job, j1310.

*Anchors: `fleet-deck/fabric_deck.py::def _show`*

*Observed 2026-12-06 (fabric-coordinator)*
