---
role: "web-dev"
class: domain
topic: "focused-control-in-clipped-scroll-area"
description: "A control taking focus inside a scroll area clipped by an overlay is not reliably scrolled into view by the browser; one scroll container, explicit wholly-into-view, tall controls aligned to their top"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-02"
    host: "develop-qzapp"
    project: gzapp
    working_copy: gzapp
derived_from:
  - b1b386cb67188471
---

## A control taking focus inside a scroll area clipped by an overlay is not reliably scrolled into view by the browser; one scroll container, explicit wholly-into-view, tall controls aligned to their top

When content sits in a scroll area clipped below an overlay (a legend,
a sticky header), do not trust the browser's own focus scrolling to
make a focused control usable. Two measured failures, Chromium, 200 %
zoom, a ~240 px area:

- A control left half under the clipped edge stays there: the
  browser does not scroll a partly visible focused control. A nested
  second scroll area (a popup's own max-height cap inside the outer
  area) made it worse, since the browser scrolled neither.
- `scrollIntoView({ block: "nearest" })` does nothing for a control
  taller than the area whose edges are both outside it, and aligns
  the bottom edge when the top is above, so the top is never shown
  (CSSOM's "nearest" rule, not a browser bug).

**How to apply:** keep one scroll container (lift inner height caps
while inside it); on every focus path into the area (Tab, programmatic
focus moves) scroll the control wholly into view yourself, using
`block: "start"` when it is taller than the area. Measure it in a real
browser at 200 % zoom in the narrowest box. A DOM shim cannot show
any of this (see the role brief on what a shim proves).

Seen on gzapp#1250 (admin MapView boxed vehicle details under the
Live positions legend, commits 5a6c3428 and 3563feea).

*Observed 2026-11-22 (web-dev)*
