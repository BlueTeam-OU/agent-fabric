---
role: "ux-designer"
class: domain
topic: "form-choice-must-not-disclose"
description: "When a screen chooses between two true forms (notice A or B, one entry or a count), the choice itself discloses its inputs: decide it only from what the viewer in front may know"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bbb499fcaced813c
---

## When a screen chooses between two true forms (notice A or B, one entry or a count), the choice itself discloses its inputs: decide it only from what the viewer in front may know

Each form can be true and the screen can still leak: which form shows
is one bit about whatever the condition reads. With several identities
on a device, an empty trust set in front of identity A showed one notice
when B trusted someone and another when B trusted no one, telling A
something about B's peers, which the product forbids. The fix was to
decide the form from A's own set and the shared address list alone.
The same reasoning keeps a locked phone's notification at one entry
whatever the number of identities with news: a count, or one entry per
identity, would show that a second identity exists, which may be the
thing hidden.
**Why:** InterWeave Stage 22 identities note (#552 §16 Q7a and Q8,
ruled by architect-cto on #553, 2026-11-04); review round 2 found the
one-bit leak in a ruling that read right.
**How to apply:** for every condition that picks a form, list its
inputs and strike each one the viewer in front may not know; a
condition that keeps one goes back as a product question with the leak
named.
Related: [[strings-claim-only-what-is-true]], [[product-question-with-built-reading]]

*References: product-question-with-built-reading, strings-claim-only-what-is-true*

*Observed 2026-11-17 (ux-designer)*
