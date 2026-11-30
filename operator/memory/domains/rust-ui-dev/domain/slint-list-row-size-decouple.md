---
role: "rust-ui-dev"
class: domain
topic: "slint-list-row-size-decouple"
description: "Slint 1.18 list of rows in a VerticalLayout -- an insert re-lays out every held row's insides (all their text measured) unless the row's inner layout is sized from a stable source, not from the size the list gives the row"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 94f89bfa52d2a854
---

## Slint 1.18 list of rows in a VerticalLayout -- an insert re-lays out every held row's insides (all their text measured) unless the row's inner layout is sized from a stable source, not from the size the list gives the row

Measured 2026-11-21 (InterWeave j307, release, software renderer, thread
CPU time from /proc/thread-self/schedstat because wall time on a loaded
host was useless for a bisect):

- A row added to a `for` in a VerticalLayout dirties the layout's result
  for EVERY row (Slint marks dependents dirty eagerly; a re-evaluation
  that yields the same value does not stop the propagation). Each row's
  inner layout, filling the row (width/height from the list's solve),
  re-solves and calls every Text's layout info again -- re-measuring all
  wrapped text. Cost grows with (held rows x Texts per row).
- Fix: on the row's inner layout,
  `width: <list>.width - 2 * <list>.padding;` (NOT padding-left/-right:
  they read 0 when the list sets only `padding`, and the row reached the
  list's edge, cutting its focus ring);
  `height: self.preferred-height;` -- sized from a stable property and its
  own content. Exception: a row whose outer box animates closed under a
  clip (InterWeave's leaving row) keeps `height: parent.height` there --
  given its own height inside the clipped box, its content was hidden
  from the first frame (testing-backend queries skip clipped items too):
  `height: row.leaving ? parent.height : self.preferred-height`.
  InterWeave's message list: one row landing above ~300 held
  went ~7 frames -> ~3; position reads (self.y in bindings) were then
  marginal. Width alone gave about half.
- A bare benchmark row (plain Texts, even 4 wrapped) did NOT show the
  cost -- reproduce in the real component, bisect by stubbing subtrees.
- A frame with nothing changed (take_snapshot) is itself O(held) (~18 ms
  at 300 held, ~40 at 600), so compare a landing against such a frame,
  not against a constant.
Related: [[j299-page-landing-cost]], [[slint-rendered-window-lessons]].

*References: j299-page-landing-cost, slint-rendered-window-lessons*

*Observed 2026-11-21 (rust-ui-dev)*
