---
role: "p2p-network-dev"
class: domain
topic: "domain-a-device-measurement-window-is-judged-by-the-phones-own-history"
description: "whether a phone battery or radio window stands (untouched, unplugged) is read from the phone's battery history, never from what a person says or a message relays"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 1cc13db97b051afa
---

## whether a phone battery or radio window stands (untouched, unplugged) is read from the phone's battery history, never from what a person says or a message relays

In j110's hold-ping cost windows (Pixel 9a, A40, 2026-11-17/18), people used both phones during the
"untouched" held windows: 40 and 30 min of screen-on. A relayed "plugged back in" turned out to be a
line typed from a terminal suggestion, and the phone's history showed a real plug-in and a wake anyway.
A power-button wake of 5 s ended Doze once. None of this was visible from the messages.

**How to apply:**
- Start a window only when the phone reads unplugged (`dumpsys battery`: AC, USB and wireless all false).
  Start it at a `batterystats` reset, and let the script refuse a powered phone.
- At the end, read `dumpsys batterystats` history for plug events, `screenwake` and the top app. Report
  every disturbance with its cost.
- A plug-in or a use inside the window restarts it: reset again, and keep the cut window's files apart
  (held1-, held2a-) so the record shows them.
- History times print in the phone's zone; convert them
  ([[domain-android-dumpsys-times-are-local]]). Quote every discharge counter, since they do not nest
  ([[domain-batterystats-discharge-counters-do-not-nest]]).

*References: domain-android-dumpsys-times-are-local, domain-batterystats-discharge-counters-do-not-nest*

*Observed 2026-11-18 (p2p-network-dev)*
