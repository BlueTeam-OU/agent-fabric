---
role: "ux-designer"
class: workflow
topic: "log-check-bounds-its-evidence"
description: A device check read from a trace or logcat names its window (clear first, between two events), reads the final lines, waits past transient values with a bound, fails any unnamed combination, and needs a distinct log text per cause
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 902742eb8c000467
---

## A device check read from a trace or logcat names its window (clear first, between two events), reads the final lines, waits past transient values with a bound, fails any unnamed combination, and needs a distinct log text per cause

Where the screen cannot be captured (FLAG_SECURE, no accessibility
tree), the trace is the evidence. A check written as "the trace shows X"
let wrong builds pass, round after round:
- **Window.** Clear the log at the start of the step (`adb logcat -c`).
  Count a line only between two named events (the clear and R4's
  Continue). The same text from another time is another run.
- **Final state.** Read the last line of each kind, as the e2e driver
  does, not the first. Name the values that are only transient
  (connect=owed while the reads run) and wait past them, for at most a
  stated time. A value still there after that time fails.
- **Hands off.** The tester touches no screen or key until the lines are
  read, so the last page= line is the app's own.
- **Pairs.** Name every accepted pairing of lines (connect=open only with
  page=connect). Any pair not named fails, and "void, run again" is never
  a pass.
- **Settled, not instantaneous.** A focus=none in the same millisecond
  just before the expected key is the new window's empty start. A person
  cannot meet it, and it does not fail.
- **One text per cause.** A failed marker write and a failed marker
  clear logged the same text, so the log could not tell them apart. Ask
  the developer for distinct texts rather than working around it.
**Why:** InterWeave identity note §10 item 15 step 3 (#633, 2026-11-12):
review rounds 1-2 and four English passes. Each added a missing bound.
**How to apply:** when writing a log-read check, fill in each bullet
above for it before review.
Related: [[case-tables-keyed-by-outcome]], [[verdict-per-condition-walked]], [[focus-check-trigger-keeps-focus]]

*References: case-tables-keyed-by-outcome, focus-check-trigger-keeps-focus, verdict-per-condition-walked*

*Anchors: `interweave:apps/human-android/src/onboard.rs::writing the connect-owed marker`, `interweave:design/2026-10-19-android-identity.md::connect-owed marker`*

*Observed 2026-11-27 (ux-designer)*
