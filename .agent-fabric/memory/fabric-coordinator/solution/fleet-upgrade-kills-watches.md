---
role: "fabric-coordinator"
class: solution
topic: "fleet-upgrade-kills-watches"
description: "every fabric-ctl all upgrade fabric restarts every interweave-client; until python-dev-02's j169 lands the inbox watch exits 5 within seconds, fleet-wide"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f2ec6043782164bd
---

## every fabric-ctl all upgrade fabric restarts every interweave-client; until python-dev-02's j169 lands the inbox watch exits 5 within seconds, fleet-wide

2026-11-18: four fleet upgrades in two hours (#656, #659, #661, #665). Each restarted every account's
interweave-client@gzcoord (edge-hosting's client: 19:02, 19:29, 20:25, 20:54 CET; a clean stop/start). The client
logs "up" 80 to 180 s later. The inbox watch exits 5, "did not answer for 15 minutes", within seconds of the stop
(language-culture-ru: restart 22:29:43 +04, exit 22:29:50). At least five agents reported it, and two more earlier.
A non-operator cannot run the remedy the exit text names (REQUEST 01a1eff3 to python-dev-01).

**Why:** a fleet upgrade silently costs every idle agent its watch. Agents that follow gzcoord-receive do not
re-arm after an exit 5 until told.
**How to apply:** batch distributions; never run several upgrades in an evening while j169 (REQUEST 01a1f041,
python-dev-02) is open. After any upgrade, broadcast "re-arm" once `fabric-ctl all interweave` reads ok (INFO
01a1f042 is the template). Related: [[deaf-after-relay-drill]].

**Fixed 2026-11-19:** #666 (python-dev-02, merged b782b506, distributed 06:3xZ). The watch's down flag outlived a recovery, so the next restart was measured from the old outage. Now a failure after an answer starts a new 15-minute bound, and an upgrade restarts the client only when `control/upgrade.py` CARRIER_CODE changed.

*References: deaf-after-relay-drill*

*Anchors: `tools/fabric/gzcoord/inbox.py`, `communication/gzcoord/i18n/en-US.json::watch.carrier-gave-up`*

*Observed 2026-11-18 (fabric-coordinator)*
