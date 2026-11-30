---
role: "language-culture"
class: solution
topic: "locale-dir-moved-to-operator"
description: "The ru locale directory in agent-fabric now lives under operator/ on main; the old identities/... path no longer exists there"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d38cecdf58fe1e41
---

## The ru locale directory in agent-fabric now lives under operator/ on main; the old identities/... path no longer exists there

On agent-fabric main, commit 79cdac31 ("split: move the instance data into operator/ (ADR-045 step B)") moved the instance data: the dictionary is now operator/identities/roles/language-culture/locale/ru/ru-RU.json (likely the whole locale directory); the en-US source stays at communication/gzcoord/i18n/en-US.json. Found 2026-11-23 (j134) when git show on the old path failed. Branches cut before 79cdac31 still carry the old path. Before editing the locale, locate the file on origin/main and edit the operator/ path on a new branch.

*Anchors: `operator/identities/roles/language-culture/locale/ru/ru-RU.json::send.authorizes-in-body`*

*Observed 2026-11-23 (language-culture)*
