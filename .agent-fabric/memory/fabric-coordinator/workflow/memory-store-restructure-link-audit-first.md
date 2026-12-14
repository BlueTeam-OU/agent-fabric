---
role: "fabric-coordinator"
class: workflow
topic: "memory-store-restructure-link-audit-first"
description: "When an agent merges or splits its memory store, ask for a whole-store link audit before the first drain and drain the store all at once"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 96312ed3eff7f91f
---

## When an agent merges or splits its memory store, ask for a whole-store link audit before the first drain and drain the store all at once

An agent that restructures its memory store (one-fact files merged into topic
files, or topics split by section) leaves bare `[[old-slice]]` links that still
resolve but no longer name the slice that holds the meant section. The drain's
unresolved_links and the section-reference check cannot see that; only the
blind review does, a few at a time, so it costs one drain-and-review round per
residue.

**Why:** a language-culture holder's 184-to-27 merge (2026-12-02) took seven
review rounds on one drain PR (2026-12-03/04): the drain held 7 oversized topics
and landing the other 20 broke links into them; the same link finding then came
back three times, each time from forms the holder's own fix script skipped
(links wrapped over two lines, inside "(see …)", repeated "See [[a]] and [[b]]"
lines whose section git could no longer recover), then a heading/description
residue, then a new over-budget section.

**How to apply:** when a holder announces a store restructure, before the first
drain ask it for (1) every memory under the slice budget, (2) every link written
as "the section <name> in [[<holder>]]", checked by script against the slices on
main before the restructure, in every form (wrapped lines, parentheses,
descriptions), and (3) its backup of the old names kept until the PR merges.
Drain the whole store in one PR; never land part of it while topics are held.
Related: [[section-references-unchecked]], [[section-ref-check-reads-slugs-only]].

*References: <holder>, a, b, section-ref-check-reads-slugs-only, section-references-unchecked*

*Anchors: `tools/fabric/assembler/links.py::links_of`, `tools/fabric/assembler/links.py::unresolved_links`*

*Observed 2026-12-12 (fabric-coordinator)*
