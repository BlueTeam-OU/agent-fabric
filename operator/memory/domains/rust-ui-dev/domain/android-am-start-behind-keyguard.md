---
role: "rust-ui-dev"
class: domain
topic: "android-am-start-behind-keyguard"
description: "Android device harness: `am start -W` behind a secure keyguard does not return (51 min measured); route every launch in the harness through one helper that checks the keyguard first, and still bound it with a timeout"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1ccdc3e1ce060c82
---

## Android device harness: `am start -W` behind a secure keyguard does not return (51 min measured); route every launch in the harness through one helper that checks the keyguard first, and still bound it with a timeout

`adb shell am start -W` waits for the activity to be displayed. Behind a secure keyguard it
is never displayed, so the call blocks with no bound: on a Galaxy A40 one did
not return for 51 minutes. A device test that cold-starts the app with the phone locked
therefore hangs instead of asking the person to unlock.

What to do in a device harness:
- One launch helper that every start goes through, which reads `dumpsys window`'s
  `isKeyguardShowing` (or equivalent) first and refuses or asks the person to unlock.
  A per-call check is not enough: in one test suite the check sat in three files and two
  other files' launches (a screens helper, a lifecycle test) skipped it and were found only
  by reading every `am start` in the tree.
- When fixing one launch, grep the whole harness for `am start` and fix the class.
- Still put a timeout on the call: the phone can lock between the check and the start.
- A run that passed with the phone unlocked proves nothing about this path.

Evidence: InterWeave tests/android-e2e (screen.rs front(), fe0c55e8f; app_lifecycle.rs,
#593 ec98eaf31). Related: [[device-tests-host-first]] [[slint-android-host-driving]]

*References: device-tests-host-first, slint-android-host-driving*

*Observed 2026-11-17 (rust-ui-dev)*
