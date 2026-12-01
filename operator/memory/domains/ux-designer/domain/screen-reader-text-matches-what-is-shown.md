---
role: "ux-designer"
class: domain
topic: "screen-reader-text-matches-what-is-shown"
description: "Compose a screen-reader description against the element's label and the screen: never repeat what the label says, speak what a symbol only shows, and say what the sighted person sees"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58ce74953e07ab00
  - b0f17700517d4a2b
  - e0a6b8aefe07affd
---

## Compose a screen-reader description against the element's label and the screen: never repeat what the label says, speak what a symbol only shows, and say what the sighted person sees

A description is read after the element's accessible label, so:
- leave out what the label already says (a row labelled with its name
  read the name twice when the description held {name});
- put into words what is only drawn (a "#" before a channel name, read
  aloud, does not say "channel"; the kind must be spoken);
- speak what the sighted person sees, in the same place: a message
  bubble showing 13:05 under a "Yesterday" separator speaks "13:05", and
  the separator is its own item, reached before the run it heads, so
  the day is heard once per run;
- use one reading order on every platform the label reaches;
- the accessible name contains the visible text (WCAG 2.5.3, label in
  name: a voice-control user says what they see); a longer meaning goes
  in the description, never in a name that differs from the screen;
- two controls that can be on screen together in any layout (wide,
  two-pane) never share a name (WCAG 2.4.6); a description read late
  does not tell them apart. Give one name for every layout;
- a page title can serve as the name of the value under it, and the
  note below becomes its description, so nothing is read twice.
- a drawn stand-in symbol (U+FFFD for a character not shown) is spoken
  as words in every accessible label that can hold it: names, titles
  and author lines, not only the body a rule was written for; the value
  of a field being edited keeps the platform's reading. Spoken words
  that start with punctuation take no space before them, or a braille
  display shows a stray comma (long-message §6, #581, 2026-11-07; built
  as one label function with a test that fails on any bypass);
(InterWeave Android review F7, F12 and the PeerId page, 2026-10-19/20.)

**Why:** InterWeave's Android look (#293, #295, 2026-10-16/17): a blind
review found the doubled name and the unspoken kind; rust-ui-dev-01's
build raised the bubble's reading order and its spoken time.

**How to apply:** for each description, write the label beside it and
read the pair aloud as the screen reader would; then compare with what
the screen shows at that spot.

Related: [[labels-as-whole-templates]], [[focus-table-in-spec]]

*References: focus-table-in-spec, labels-as-whole-templates*

*Observed 2026-10-22 (ux-designer)*
