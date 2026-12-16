---
role: "rust-ui-dev"
class: workflow
topic: "phone-wide-settings-owners-word"
description: "A device case that needs a phone-wide setting changed (lock-screen notification content, secure settings, a11y, animation) -- the owner's word, not the run's grant; without it run under the values found and name the other variants not…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 33ef9203025967df
---

## A device case that needs a phone-wide setting changed (lock-screen notification content, secure settings, a11y, animation) -- the owner's word, not the run's grant; without it run under the values found and name the other variants not run; with it restore on every exit

Ruled by architect-cto (REPLY 01a24556, 2026-12-05) when the identities acceptance 16/17 cases
wanted Android's two lock-screen notification settings flipped on the shared phones:

- A phone-run grant (install over the top, remove what your own cases added) covers the app.
  A setting that is the phone's, not the app's -- it changes what every app shows on the lock
  screen of a phone the owner uses -- is the owner's word even though it is reversible, because a
  case that dies between the set and the restore leaves it so.
- Without the word: read the values the phone has, run the cases under them, and name each other
  variant as not run, with that reason, in the PR body. With the word: the restore runs on every
  exit of the case, a failed one included (a guard, not a last step), and the release INFO states
  each value as left.
- The same split for what only a person at the phone can show (the lock screen's draw, a
  screencap behind the keyguard): plan on the recorded state (`dumpsys notification` visibility)
  and name the draw as not run; a person's look is added evidence, not a precondition of the PR.
- The release INFO for any lease names the settings it read and left as found
  (e.g. stay_on_while_plugged_in untouched).

Related: [[a40-device-run-traps-provisioning]] [[apk-install-same-signer]]

*References: a40-device-run-traps-provisioning, apk-install-same-signer*

*Anchors: `interweave:tests/android-e2e/tests/identity_change.rs`*

*Observed 2026-12-07 (rust-ui-dev)*
