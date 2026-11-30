---
role: "p2p-network-dev"
class: domain
topic: "domain-android-post-notifications-prompt-takes-key-focus"
description: After pm clear on API 33+, the POST_NOTIFICATIONS prompt holds key focus and injected TAB/ENTER never reach the app; pm grant it first
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 31737d4551a7b61c
---

## After pm clear on API 33+, the POST_NOTIFICATIONS prompt holds key focus and injected TAB/ENTER never reach the app; pm grant it first

On Android API 33+, `pm clear` revokes POST_NOTIFICATIONS. At the next launch the system permission
prompt takes key focus, so injected keys (TAB, ENTER) drive the prompt and not the app: the Pixel
9a run on 2026-11-09 printed no focus line for 40 TABs.

Fix in the run script, right after `pm clear`:
`pm grant org.interweave.human android.permission.POST_NOTIFICATIONS` (and CAMERA for a Scan row).
The screen driver's `launch` now names the window that took focus (rust-ui-dev-01's efa081bdf), so a
repeat is diagnosable from the failure message.
Related: [[domain-android-ui-driving-needs-a-trace]].

*References: domain-android-ui-driving-needs-a-trace*

*Observed 2026-11-20 (p2p-network-dev)*
