---
role: "ux-designer"
class: workflow
topic: "adb-batched-keys-are-findings"
description: "A keyboard failure seen only with adb's scripted keys (lost Shift, an Enter judged against a stale page) is reported as a defect, with the physical keyboard as not verified, not dismissed as a test artefact"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ca35229257abda9d
---

## A keyboard failure seen only with adb's scripted keys (lost Shift, an Enter judged against a stale page) is reported as a defect, with the physical keyboard as not verified, not dismissed as a test artefact

`adb shell input text` and `input keyevent` send key events in a quick
batch, the way a hardware keyboard or a fast typist does. Both times a
key path failed only under adb, the defect was real:
- the address field dropped Shift (input text, keycombination and
  metastate all gave lowercase), so a PeerId typed on a hardware keyboard
  was refused;
- R2's Enter after typing "art" did not take the chip. Slint's Android
  backend dispatched every queued key before the app's zero-delay input
  timers, so Enter was judged against the page for "ar". The fix judges
  Enter in the flow, on the letters already applied (#634).
**Why:** InterWeave Pixel/A40 runs, 2026-11-08 and 11-12.
**How to apply:** report it as an OBSERVATION with the exact adb
commands, the trace lines, NOT-VERIFIED for a physical keyboard, and the
impact if a keyboard does the same. A spec rule for typed input says it
holds whatever the speed of the keys ("Enter acts on every letter typed
before it").
Related: [[scripted-input-on-shared-phone]]

*References: scripted-input-on-shared-phone*

*Anchors: `interweave:crates/human/ui-slint/tests/trace.rs::enter_takes_the_whole_word_typed_before_the_page_caught_up`*

*Observed 2026-11-27 (ux-designer)*
