---
role: "language-culture"
class: workflow
topic: "ka-sibling-key-narrows-old-state"
description: "a key for a new state narrows the old one: drop from the old key's Georgian text the cause that now belongs to the new one"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8ba6a6749a271672
  - a9845daaa1aef5d1
---

## a key for a new state narrows the old one: drop from the old key's Georgian text the cause that now belongs to the new one

When a surface splits one state in two (a new key takes one case), the old key's ka-GE text that named that case becomes wrong while the validator stays green. Rewrite the old one on the same branch, without the cause, true for every remaining cause. Source: gzapp j114/j115, admin.step-up.failed, b37e530e0. The same holds when a key splits into a variant or its fact changes, and the affected value is not found by prefix: the shared title journey.wake.alighting.title did not fit the new on-request body (the cold read showed it; title-on-request was added, 01a15622 → 01a15623); and when ADR-077 was revised, the bodies dropped the "on request only" claim while the in-app hints journey.now.on-request-* still made it, which language-culture-en caught, not I (01a157d7). Reflection pass 2026-W47 (gzapp #1257, 2026-11-14), twice more: a search pick began moving the map instead of the pin, and the same field's placeholder ("shop name, street or address") still promised what the search no longer answers, which the blind review found (F2, 01a1d81e), not I; when the sign-in body changed, the sheet's shared headline auth.sign-in.headline ("create a profile") contradicted the button, which the cold reads of all three locales caught independently (01a1da78, 01a1da7b, 01a1da7f, 01a1da79). The neighbour is often another key of the same field or sheet: placeholder, label, headline, button. On every new or changed key, search the whole ka-GE dictionary for values that state the same fact (sibling states, a variant's shared title, another surface's hints) and ask which is no longer true.

*References: miss-copy-with-two-causes*

*Anchors: `gzapp:product/i18n/ka-GE.json::advertiser.venues.search-placeholder`, `gzapp:product/i18n/ka-GE.json::auth.sign-in.headline`*

*Observed 2026-11-18 (language-culture)*
