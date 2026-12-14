---
role: "rust-ui-dev"
class: workflow
topic: "a40-device-run-traps-provisioning"
description: "Driving the InterWeave app on a test phone over wireless adb -- a conversation opened is read and leaves the list; host-side timing is seconds off; FLAG_SECURE onboarding; cases that provision their own config replace the person's profile"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ede51ee1b07b051f
---

## Driving the InterWeave app on a test phone over wireless adb -- a conversation opened is read and leaves the list; host-side timing is seconds off; FLAG_SECURE onboarding; cases that provision their own config replace the person's profile

Driving the InterWeave app on a test phone (A40, Pixel) over wireless adb. Learned in j89
(2026-11-04, `apps/human-android/device-runs/2026-11-04-samsung-a40.md`); the provisioning
bullet corrected 2026-12-05 after j353's runs.

- **Opening a conversation reads it, and a read, unkept conversation leaves the store (ADR-0044), so it
  drops off the list.** A TAB walk after that sees one row fewer. Screenshot the list before calling
  something a reach defect. The chat cases (`human_chat.rs on_a_device`) make fresh unread conversations.
- **Host-clock timing over wireless adb is seconds off** (~10 s): time a tap-to-draw on the phone itself,
  in one `adb shell '...; date +%s.%N; screencap ...'`.
- `am start -W` hangs while the keyguard shows: check `dumpsys trust` deviceLocked and
  `isKeyguardShowing` first and put `timeout` on it. Behind a secure keyguard the app's Service stops
  within a second and debug broadcasts reach no receiver (A40, 2026-12-05): an unlock is the owner's step.
- The onboarding window is FLAG_SECURE, so a screencap of R1/K1 is empty. Read the `ui-trace` `identity=`
  and `warns=` lines instead.
- **Any android-e2e case that provisions its own test config replaces the profile on the phone** --
  not only `provision`: `human_chat`'s device case does too. On 2026-12-03 I ran it as a "setup step" on
  a Pixel whose first identity the owner had just made by hand; the profile was gone, and it took a
  second uninstall on the owner's word and the owner making the identity again. So, before a run on a
  phone that holds a person-made profile: read each case's setup and list the ones that provision; run
  none of them there; write in the release INFO that none ran. A case that needs peers or arrivals gets a
  debug-only hook through the app's own path instead (PR 3's ARRIVE), and the PR names what the hook
  does not prove. Promotion owed (a threads item): the provisioning cases should refuse when a profile
  they did not write is present, unless an explicit opt-in is set.
- A plain uiautomator dump shows Slint as one empty View, with TalkBack on or off (no AccessKit adapter;
  plan section 19 TalkBack carry).

Related: [[apk-install-same-signer]] [[phone-wide-settings-owners-word]]

*References: apk-install-same-signer, phone-wide-settings-owners-word*

*Anchors: `interweave:crates/human/android-platform/src/stand_in.rs::write_private_atomic_within`, `interweave:tests/android-e2e/tests/human_chat.rs::on_a_device_the_phone_chats_over_the_relayed_path_with_a_stand_in_as_the_control`, `interweave:crates/human/ui-slint/src/trace.rs::warns=`*

*Observed 2026-12-07 (rust-ui-dev)*
