---
role: "p2p-network-dev"
class: domain
topic: "domain-android-am-start-blocks-behind-a-secure-keyguard"
description: "an adb-driven device case whose launch uses am start -W hangs with no bound while a secure keyguard shows; read the keyguard first and bound every launch"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - f700149092b2de36
---

## an adb-driven device case whose launch uses am start -W hangs with no bound while a secure keyguard shows; read the keyguard first and bound every launch

`am start -W` behind a secure keyguard does not return: on a Samsung A40 (API 30) a case hung 51 min,
another 38 min, until a person unlocked the phone. The install and the instrumentation still work
behind the keyguard, so a run looks healthy up to its first launch.

**How to apply:** every launch path of a host-side screen driver goes through one function that reads
`dumpsys window` (`isKeyguardShowing`, `deviceLocked`) first and refuses, naming the unlock it needs, and
the launch itself has a bound. Check the keyguard of each phone before a run starts, not only at the
first failure. A phone that is only "unlocked" (not lock-free) locks again when its screen times out:
the owner's stay-awake setting (`stay_on_while_plugged_in`) keeps it open, and changing it re-arms the
keyguard (see [[workflow-a-phone-setting-is-restored-to-what-was-read]]). InterWeave holds this in
`tests/android-e2e/src/screen.rs` `front()` (fe0c55e8f, #600).

*References: workflow-a-phone-setting-is-restored-to-what-was-read*

*Observed 2026-11-18 (p2p-network-dev)*
