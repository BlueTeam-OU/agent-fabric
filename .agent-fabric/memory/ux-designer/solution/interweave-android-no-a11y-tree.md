---
role: "ux-designer"
class: solution
topic: "interweave-android-no-a11y-tree"
description: "Whether InterWeave's Android build can be checked with TalkBack yet (Slint version gate)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fc5b980bf52a131a
---

## Whether InterWeave's Android build can be checked with TalkBack yet (Slint version gate)

On 2026-12-01 InterWeave's origin/main still pins Slint =1.18.1 (Cargo.toml line ~301), which has no AccessKit adapter on Android, so the Android build exposes no accessibility tree and every TalkBack/screen-reader check on Android stays blocked, not passed. Re-check by grepping the slint pin in origin/main Cargo.toml before taking a TalkBack job (ux-designer-01 j105, re-blocked to 2027-01-04).

**Why:** a clock blocker clearing does not mean the platform gap closed; the pin is the fact.
**How to apply:** when a TalkBack/Android a11y job unblocks on a clock, check the Slint pin first; if unchanged, re-block rather than start.

*Anchors: `interweave:Cargo.toml::slint = { version = "=1.18.1"`*

*Observed 2026-12-01 (ux-designer)*
