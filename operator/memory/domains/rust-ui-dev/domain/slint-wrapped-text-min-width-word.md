---
role: "rust-ui-dev"
class: domain
topic: "slint-wrapped-text-min-width-word"
description: "A word-wrapped Slint Text's implicit min-width is its longest word; under clip a too-wide word is cut, not broken"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 9575183a1f86732f
  - c4b676a22cf3e6ce
---

## A word-wrapped Slint Text's implicit min-width is its longest word; under clip a too-wide word is cut, not broken

Slint 1.18.1: a `wrap: word-wrap` Text's implicit min-width is its longest word, so inside a layout narrower than that
word the Text is laid out wider than its parent and a `clip: true` parent cuts the word — parley's mid-word break
(OverflowWrap::Anywhere) never happens. Set `min-width: 0px` on the Text so the parent's width reaches it.
Found 2026-11-24 in FocusHeading (crates/human/ui-slint/ui/app.slint), commit cb9d81d79; test
tests/identities.rs at_twice_the_text_the_title_is_whole_or_wrapped_never_cut. Related: [[slint-layout-traps-seen-rendered]].

The same Slint cannot ellipsise ONE word inside a word-wrapped Text: an over-wide word breaks mid-word
(once min-width lets it) and is never ellipsised. ux-designer's ruling (2026-11-24, on main in #751): a
wrapped heading breaks inside a too-wide word rather than ellipsising — ellipsis hides letters from the
person who enlarged the text (WCAG 1.4.4), a mid-word break is allowed (1.4.10). Do not build a
measure-the-longest-word workaround that ellipsises the whole title instead.

*References: slint-layout-traps-seen-rendered*

*Observed 2026-12-01 (rust-ui-dev)*
