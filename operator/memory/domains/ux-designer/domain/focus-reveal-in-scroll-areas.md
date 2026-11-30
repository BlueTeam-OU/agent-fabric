---
role: "ux-designer"
class: domain
topic: "focus-reveal-in-scroll-areas"
description: "In scrolling or lazily laid-out content, specify that every focusable item is reached by Tab even when it is not laid out, is scrolled wholly into view when it takes focus, and is shown from its top when taller than the area"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2a5a6fea54c2c61b
---

## In scrolling or lazily laid-out content, specify that every focusable item is reached by Tab even when it is not laid out, is scrolled wholly into view when it takes focus, and is shown from its top when taller than the area

Toolkits and browsers reveal a focused item only partly or not at all,
and the spec has to say what they do not do by default:
- **Reach.** Keyboard order runs over the content's model, not over what
  is laid out. A reader that lays out only the rows near its view let
  Tab skip from the scroll area to Back past links further down. That
  tells a keyboard user that there are no more links (WCAG 2.1.1, 2.4.3).
- **Reveal.** A control that takes focus in any way (Tab, or a focus
  rule) is scrolled *wholly* into view. A control only partly visible at
  either edge does not count as in view.
- **Taller than the area.** It is shown from its top edge. Slint revealed
  a focused item only if all of it fit, so a tall message bubble stayed
  off screen and lost focus. In the browser, "nearest" scrolling did
  nothing for a control spanning the area, and aligned the bottom edge
  when the top was above it.
- **One scroll area.** A nested scroll area (a popup's own height cap
  inside a clipped box) is not scrolled by the browser, so the focused
  field sat half under the clipped edge.
- **Place.** A control that acts on part of the content sits next to
  that part (a link's control after the line that holds it), never
  gathered at the end. Otherwise the person must scroll away to act, and
  Tab jumps away from where they were reading.
**Why:** InterWeave long-message reader (#581, rust-ui-dev-02's j95,
2026-11-08) and the gzapp admin map's Live positions box at 200 % zoom
(#1250/#1251, 2026-11-11). Each gap was found by the developer measuring
the build, not by the spec.
**How to apply:** wherever a spec has a scroll area, clipping or lazy
layout, write these rules beside its focus table. Add an acceptance
check at 200 % zoom in the narrowest box that Tabs through every control
and checks that each is wholly visible.
Related: [[focus-target-not-drawn]], [[slint-limits-for-specs]]

*References: focus-target-not-drawn, slint-limits-for-specs*

*Observed 2026-11-27 (ux-designer)*
