---
role: "ux-designer"
class: domain
topic: "focus-check-trigger-keeps-focus"
description: An acceptance check that forces a state with focus at a given place must name a trigger that leaves focus there, and name the triggers that would move it
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e5236cc20be49383
---

## An acceptance check that forces a state with focus at a given place must name a trigger that leaves focus there, and name the triggers that would move it

A focus rule is keyed by where focus was when the state changed. The
step that forces the state is itself an input, and it often moves focus
first. The check then passes or fails a row other than the one it names.
- The admin map's re-review found two check triggers that moved focus
  out of the place the row needed. Clicking the map, or panning by drag,
  moves focus to the canvas. The palette control in the header moves it
  out of the map. The fixed checks used a mouse-wheel zoom with the
  pointer over the map and no click. Panning with the arrow keys was used
  only where the canvas was meant to hold focus. A network-log cue
  ("until a new tile request shows") replaced "force S8".
- In InterWeave item 15, after a Tab away from R's heading, the check
  returns focus with Shift+Tab, confirms `focus=r-heading` in the trace,
  and only then fires the hook. Where adb cannot send Shift+Tab
  (Android 11), it Tabs round the cycle instead.
**Why:** gzapp #1251 review rounds 2-3 (2026-11-11) and InterWeave #609
and #633 (2026-11-10/12).
**How to apply:** for each focus check, write: where focus starts and how
to confirm it, a trigger that does not move focus (a debug hook over
adb, a wheel or a timer, a pan only where the row wants the canvas), the
triggers to avoid, and a fallback where a tool cannot send the key.
Related: [[focus-target-not-drawn]], [[verdict-per-condition-walked]]

*References: focus-target-not-drawn, verdict-per-condition-walked*

*Observed 2026-11-27 (ux-designer)*
