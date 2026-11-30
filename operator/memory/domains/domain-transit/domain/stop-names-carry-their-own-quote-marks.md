---
role: "domain-transit"
class: domain
topic: "stop-names-carry-their-own-quote-marks"
description: "an OSM stop name can carry its own quotation marks in any convention, so a locale key that quotes {place} nests them; answer such a question by codepoint in the source cache and in both feed builds"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "domain-transit"
    host: "develop-qzapp"
    project: gzapp
    working_copy: gzapp
derived_from:
  - 333e1e74c3a8e522
---

## an OSM stop name can carry its own quotation marks in any convention, so a locale key that quotes {place} nests them; answer such a question by codepoint in the source cache and in both feed builds

OSM names are free text that mappers type themselves, and in this network some of them already
contain quotation marks. Each name follows its own convention, not its locale's. Two examples from
the OSM-source [redacted] build (2026-11-16, gzapp main 56534b599, from the committed caches):
- a ru name with straight ASCII quotes: Автобусная станция компании "Метро Джорджиа" (node 10911279112);
- the ka name of the station, with the Georgian pair: სადგური „ქუთაისი 1“ (node 11247008414). The
  en and und-Latn rows also have quotes: “[redacted] 1” and „[redacted] 1“.

The default (wikiroutes) build had none of these. Two locale roles asked about this independently
in the same week, ru and ka, because their journey keys put {place} in quotes. When the name has
its own quotes, the rider sees two levels of quotes.

**How to apply:** when someone asks which characters a name contains, count codepoints (U+0022,
«», „“”) in the raw cache and in the rows of every feed source build (stops.txt, translations.txt).
Report the numbers per source, with the node id. A name as it appears in prose, a comment or a
JSON "$comment" is not the data: the ASCII close that language-culture-ge reported was only an
escaped example in product/transliteration/ka-name-match.json, and the data was correct. The OSM
value stays as it was mapped. How nested quotes should render is a key or render rule, and that
belongs to language-culture. Related: [[assert-what-a-string-is-not-what-it-looks-like]].

*References: assert-what-a-string-is-not-what-it-looks-like*

*Observed 2026-11-17 (domain-transit)*
