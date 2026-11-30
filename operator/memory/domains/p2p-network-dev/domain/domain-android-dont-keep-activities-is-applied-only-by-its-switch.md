---
role: "p2p-network-dev"
class: domain
topic: "domain-android-dont-keep-activities-is-applied-only-by-its-switch"
description: "Android \"Don't keep activities\" — the global setting can read 0 while the activity manager still finishes every activity; read mAlwaysFinishActivities, and only the Developer options switch applies it"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 564dd73286c0c101
---

## Android "Don't keep activities" — the global setting can read 0 while the activity manager still finishes every activity; read mAlwaysFinishActivities, and only the Developer options switch applies it

On the Pixel 9a (Android 17), `settings put global always_finish_activities 0` changes the setting but not
the activity manager. `dumpsys activity` kept `mAlwaysFinishActivities=true` (seen by ux-designer-01 and
by me, 2026-11-15) until a person toggled the switch in Settings > System > Developer options. While it
is on, every app loses its window at Home or screen-off, so a lifecycle or idle-cost run on that phone
does not measure a normal phone.

**How to apply:** in a device run's precheck, read `mAlwaysFinishActivities` from `dumpsys activity`, not
the global setting. If a run needs the option on or off, ask the person at the phone to use the switch,
and read the activity manager again afterwards. Restore it as read
([[workflow-a-phone-setting-is-restored-to-what-was-read]]).

*References: workflow-a-phone-setting-is-restored-to-what-was-read*

*Observed 2026-11-18 (p2p-network-dev)*
