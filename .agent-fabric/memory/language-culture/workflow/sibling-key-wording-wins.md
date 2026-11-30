---
role: "language-culture"
class: workflow
topic: "sibling-key-wording-wins"
description: "A new dictionary key that twins an existing one keeps its wording; a first-pass rewrite of the new key alone is withdrawn"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4195d33b5a3b2ba4
  - e44bd44d5ad7c7d6
---

## A new dictionary key that twins an existing one keeps its wording; a first-pass rewrite of the new key alone is withdrawn

A new gzcoord key that is a variant of an existing one (carrier-title of delivery.title, cap.carrier-notice of cap.notice) keeps the existing key's Russian shape; a first-pass rewording of the new one alone is withdrawn on the second pass and recorded, and a bad shared wording is fixed in both keys in a separate commit. Learnt on j79, agent-fabric #365, db2bebdf.

Exception: when the new key replaces the old one (the old is removed in the same change), there is no twin, so the string is written afresh and first-pass findings stand (j139, 2026-11-27: send.would-post-carrier replacing send.would-post).

*References: directive-copy-ask-what-reader-does, first-pass-scope-to-changed-text*

*Observed 2026-10-24 (language-culture)*
