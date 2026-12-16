---
role: "fabric-coordinator"
class: solution
topic: "city-rule-stays-decks-unredacted"
description: "a review finding that gzapp's city-name hygiene rule redacts a gzapp.decks path predates scope own; the rule stays, gzapp.decks is no longer redacted"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6fab8cf11daa020f
---

## a review finding that gzapp's city-name hygiene rule redacts a gzapp.decks path predates scope own; the rule stays, gzapp.decks is no longer redacted

gzapp's `.agent-fabric/hygiene.json` city and country entries (`\bkutaisi\b`, `\bgeorgia\b`) carry `"scope": "own"` since gzapp 6970fe5e1 (2026-11-27): they withhold the name in gzapp's own slices and fabric domain slices only. gzapp.decks has no hygiene file of its own.

gzapp.decks#42 round-1 F3 (drain 2026-11-17, before scope own) asked to exempt repository paths and deck ids, because "[redacted]-mayor" hid the deck folder `<city>-mayor/`. Decided 2026-12-12 (j76): no exemption — the rule stays as the owner ruled 2026-11-19 (gzapp, the app, city-neutral; other projects may name a place). The drain of 2026-12-07 (gzapp.decks ce6383b5c) already restored `kutaisi-mayor` in `brand-comms/solution/deck-contact-line-gzapi-ge.md` and "780 Kutaisi stops" in `brand-comms/threads.md`, read on gzapp.decks main 2026-12-12.

**How to apply:** a redaction finding on a drain from before 2026-11-27 in a project other than gzapp is answered by reading that project's main, not by narrowing the pattern. An exemption for paths inside gzapp's own slices would leak the city the rule withholds. Related: [[drain-stale-sibling-hygiene-redacts]].

*References: drain-stale-sibling-hygiene-redacts*

*Anchors: `gzapp:.agent-fabric/hygiene.json::"scope": "own"`, `gzapp.decks:.agent-fabric/memory/brand-comms/solution/deck-contact-line-gzapi-ge.md::kutaisi-mayor`*

*Observed 2026-12-12 (fabric-coordinator)*
