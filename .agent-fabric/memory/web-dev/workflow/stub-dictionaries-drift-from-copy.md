---
role: "web-dev"
class: workflow
topic: "stub-dictionaries-drift-from-copy"
description: "When a change alters behaviour that UI copy describes, or language-culture rewords a key: stub t() tables in tests and comments that quote the copy go stale and no test fails"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 74407e6b50ffd314
---

## When a change alters behaviour that UI copy describes, or language-culture rewords a key: stub t() tables in tests and comments that quote the copy go stale and no test fails

Many web test files stub `t()` with their own table of key → text, and
copy prose that looks like the real value into it. Comments sometimes
quote the copy too. When the behaviour that copy describes changes, or
language-culture rewords the key, these copies keep the old text. Nothing
asserts on them, so no test fails and no one is reminded. On one PR the
reviewer caught this twice: a fixture still said "move the pin" after a
pick had been changed to move the map, and two fixtures plus a code
comment still quoted a search placeholder that had been reworded.

**How to apply:**
- If your change makes a key's copy untrue, grep the key across `src/`,
  test tables included, before you deliver. Grep the old text as well.
- In a comment, name the key and paraphrase what it says. Never quote
  the value, because the quote drifts with the next rewording.
- In a test that asserts on rendered copy, read the real dictionary (as
  PlaceSearchField.test.tsx does with `EN[...]`). Do not use a stub
  value.
- Stronger home, proposed and not yet built: a check that every stub
  value either matches the product dictionary or is obviously
  placeholder text.

Verified on gzapi-org/gzapp origin/main, 2026-11-17:
apps/advertiser_web/src/app/localeSwitch.test.tsx:100-101 carries its
own stubs. product/i18n en-US advertiser.venues.search-hint and
.search-placeholder are the current values.

Sources (GZCoord): 01a1d802-ff7b-7f67-9040-5a8303671102,
01a1d806-bf56-7412-a580-8fc0a8ca1fd8, 01a1d842-deb0-71bd-853f-e61e9db14a77,
01a1d84d-d622-7509-847c-215840d341fd.
Related: [[joined-localized-strings-are-a-key]].

*References: joined-localized-strings-are-a-key*

*Anchors: `gzapp:apps/advertiser_web/src/app/localeSwitch.test.tsx::advertiser.venues.search-placeholder`, `gzapp:apps/advertiser_web/src/features/venues/PlaceSearchField.test.tsx::EN["advertiser.venues.search-hint"]`*

*Observed 2026-11-17 (web-dev)*
