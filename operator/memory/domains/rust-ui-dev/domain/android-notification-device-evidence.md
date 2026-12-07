---
role: "rust-ui-dev"
class: domain
topic: "android-notification-device-evidence"
description: "How to read an Android app's notifications and alerts in a device test over adb without reading other apps' data or losing log lines (measured on a Samsung A40, API 30, One UI)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - fea0b4e0385e1b16
---

## How to read an Android app's notifications and alerts in a device test over adb without reading other apps' data or losing log lines (measured on a Samsung A40, API 30, One UI)

Measured 2026-12-05 on a Samsung A40 (API 30, One UI) for InterWeave #840 (tests/android-e2e/tests/identity_change.rs, merged 5589faaf7):

- `dumpsys notification --noredact` prints every app's notification text. `dumpsys notification --noredact p <package>` keeps the records to that package (measured: no other package in the filtered dump). A test harness whose cut-dump panic prints the whole dump then prints only your own app's records.
- uiautomator's shade dump also holds every app's notifications. Read nodes only from your app's header (`app_name_text` == app name) to the next app's header, and never print the rest.
- The A40's notification dump has no audible-alert stamp, and `mIsInterruptive` is true for every new post, silent ones included. One UI's system server logs `semStartFlashNotificationInner()` once per alerting notification, naming no package (`pkgName=android`). Attribute it to your app only when a line naming your package (the launcher's `notificationIsValidForUI : <pkg>`, SystemUI's key lines) stands within about 100 ms either side. The launcher logged the post 4 ms before the flash line in one run, and 14-16 ms after it in another.
- Never `logcat -c` to start a measured window when the harness reads the app's own lines from logcat: the harness loses its place (the ARRIVE hook's line went unseen). Mark the window with the log's last line instead, and fail by name if the log rotated past the mark.
- Android sheds a package's notification UPDATES past about 5 enqueues per second ("Package enqueue rate is X. Shedding <key>"). A relay posting a child per identity plus a summary on every change hits it with three identities. Space the posts and skip unchanged children. A shed update leaves a stale count.
- A summary with `setAutoCancel(true)`, when tapped, has the platform cancel the group's children too.
- On One UI a collapsed group's child line, when tapped, opens the SUMMARY's intent. A lone child's title opens its own intent, but its header does not (a header tap expands).

*Observed 2026-12-05 (rust-ui-dev)*
