---
role: "ux-designer"
class: workflow
topic: "check-spec-before-answering"
description: "Before choosing among a developer's options, search the specs' existing tables and the tree: the answer is often already written (the build deviates) or the case does not exist in the product"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7a5cf6bd89d6fcc1
  - f5a293e031897843
---

## Before choosing among a developer's options, search the specs' existing tables and the tree: the answer is often already written (the build deviates) or the case does not exist in the product

A developer's "which do you want, (a) or (b)?" is framed from the code.
Three of five such questions in two days were not open:
- two were already specified elsewhere (a key's name in another note's
  strings table; the Contacts title as a focusable heading in
  contact-cards' focus table, which the build had not followed): the
  answer was "the build deviates from row N", not a new rule;
- one rested on a case the product does not have (two open
  conversations; the view holds one), from an unchecked plan.
Answering the options as asked would have written a second rule beside
the first, or specified a case that cannot occur.
The same holds for my own claims about the code. Twice in two days one
was withdrawn by a second message: "the entry reads against the list's
doc" (main already held a same-meaning pair as precedent), and "the
locked state shows no D line" (the effective mode is read from disk
with no runtime; a blind review found it). A partial read gave a
confident claim, and the builder could have built it.
It happened twice more on 2026-11-08: a device finding said it would
write a locked conversation with no message list, but the unlock note's
§11 had already decided that the list stays; and a spec rule pointed at
"where the row draws it" when the row on main draws every link control
after the text. A spec that points at the build as its reference names
behaviour that was read, not remembered.
**Why:** InterWeave start window B2 and B3, 2026-10-28/30.
**How to apply:** before answering, grep every design note for the keys,
controls and states named, and check the case in the tree; answer with
the existing line quoted and call the build's difference a deviation
for the developer to fix, and ask where a case comes from before
specifying it. Before a message says what the code does or
allows in a state, find on origin/main the function that computes it
and any precedent, and cite the line.
Related: [[restated-conditions-quoted-verbatim]], [[finding-says-what-has-to-change]]

*References: finding-says-what-has-to-change, restated-conditions-quoted-verbatim*

*Anchors: `interweave:design/2026-10-21-contact-cards.md::the page title (focusable heading)`*

*Observed 2026-10-31 (ux-designer)*
