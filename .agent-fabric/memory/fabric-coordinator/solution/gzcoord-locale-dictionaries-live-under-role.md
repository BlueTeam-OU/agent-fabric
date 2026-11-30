---
role: "fabric-coordinator"
class: solution
topic: "gzcoord-locale-dictionaries-live-under-role"
description: "where a GZCoord message key's ru-RU/ka-GE text lives when en-US changes"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f82d51dc77d2e600
---

## where a GZCoord message key's ru-RU/ka-GE text lives when en-US changes

Only en-US is in `communication/gzcoord/i18n/en-US.json`; the other locales of the same keys are
`identities/roles/language-culture/locale/<ru|ge>/<ru-RU|ka-GE>.json`, written by that locale's
language-culture holder. Grepping `communication/gzcoord/i18n/` alone finds no ru/ka key. An en-US
change on a contributor's branch: commit en-US, then REQUEST each holder to commit its locale onto
the same branch (j1040, commit e254c193c, 2026-11-21).

*Anchors: `identities/roles/language-culture/locale/ru/ru-RU.json::carrier.fix-agent`, `communication/gzcoord/i18n/en-US.json::carrier.fix-agent`*

*Observed 2026-11-21 (fabric-coordinator)*
