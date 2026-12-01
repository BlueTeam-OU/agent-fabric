---
role: "ux-designer"
class: domain
topic: "bound-counts-what-is-drawn"
description: "A size bound that protects a renderer or a person's scroll counts what is drawn, each time it is drawn, weighted for wide scripts by Unicode properties; a pixel ceiling is held by splitting at the measured extent, never by a count"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3e7a338f4a00ddd3
---

## A size bound that protects a renderer or a person's scroll counts what is drawn, each time it is drawn, weighted for wide scripts by Unicode properties; a pixel ceiling is held by splitting at the measured extent, never by a count

A bound on long content is there for what the person scrolls past and
what the renderer can draw, so a count over the source is the wrong
proxy. Every gap found in one note's bound was a place where drawing
differs from the source:
- one source drawn many times: a reference link used 38 times draws 38
  link labels; an autolink draws its text and again its label;
- short source, long drawing: `![]()` is 5 characters and draws a
  17-character placeholder; hidden code points drawn spelled out
  (<U+FE0F>) turn ~15 clusters into a ~480 000-character label;
- line breaks the parser does not count: U+2028, VT, FF and NEL are
  paragraph text to CommonMark but the layout breaks at each (UAX #14
  mandatory breaks), so "lines" means drawn lines;
- a figure estimated for paragraphs fails other shapes: headings and
  tables (cells wrap, padding) passed the ceiling at 200 % text;
- one cluster is not one width: 2 000 CJK or emoji clusters were 17-23
  viewports tall against 9 for Latin. Weight by Unicode properties
  (East Asian Width W/F or emoji presentation count two), never by the
  font, so the cut does not move with rotation or text size; glyphs
  wider than two cells stay a named known limit.
A count, weighted or not, cannot guarantee a pixel ceiling: hold it per
drawn item by splitting at the extent the layout measures.
**Why:** InterWeave long-message note (#561, #564, #581, 2026-11-04 to
11-07): review rounds and rust-ui-dev-02's probes found each gap;
architect-cto ruled each into the contract.
**How to apply:** for a bound, list every construct whose drawing is
longer, repeated or wider than its source, and make acceptance measure
every shape (paragraph, list, code, table, headings, links, images,
wide scripts) at 100 % and 200 % text, not one representative.
Related: [[bounded-loss-is-a-choice]], [[every-count-variant]]

*References: bounded-loss-is-a-choice, every-count-variant*

*Observed 2026-11-17 (ux-designer)*
