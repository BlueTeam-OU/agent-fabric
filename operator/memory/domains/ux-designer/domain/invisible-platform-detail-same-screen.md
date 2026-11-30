---
role: "ux-designer"
class: domain
topic: "invisible-platform-detail-same-screen"
description: a platform event the person cannot see (Activity recreation, view reattach) must not change what the screen shows them
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 0361f39d37a0ea4f
---

## a platform event the person cannot see (Activity recreation, view reattach) must not change what the screen shows them

Learned on add-a-peer §5.1 (PR #661, 2026-11-13): my first reading treated a recreated Activity as a new launch, so Connect could open again. The review showed the person cannot tell recreation from Home and return.
**Why:** the person builds their model from what they did, not from the app's lifecycle; a screen that changes on an event they did not cause breaks heuristic 1 (status visible) and 4 (consistency).
**How to apply:** for each rule that counts or resets, list the platform events that recreate or reattach the UI, and say for each that the person sees the same as before. Related: [[window-remade-not-a-launch]].

*References: window-remade-not-a-launch*

*Observed 2026-11-20 (ux-designer)*
