---
role: "legal-expert"
class: threads
topic: "estonian-locale-no-holder"
description: "No language-culture holder exists for Estonian, so no Estonian legal text of legal-expert-ee-eu can go out until the owner names one"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bb69fb9aef4dc6d1
---

## No language-culture holder exists for Estonian, so no Estonian legal text of legal-expert-ee-eu can go out until the owner names one

Open loose end: the fleet has no Estonian locale. On origin/main (read 2026-11-28) the language-culture locales are en, ge and ru only (operator/identities/roles/language-culture/locale/), and there is no language-culture-et login. fabric-coordinator confirmed it on 2026-11-18 (REPLY 01a1eee1) and said naming one is the owner's decision, to be put to the owner.

**Why it matters:** the charter addendum sends Estonian legal text to the Estonian locale's holder before use, so with no holder that text cannot be released at all.

**How to apply:** when a matter asks for an Estonian version (a contract, a notice), draft the English text, say up front that the Estonian version waits on an et locale holder, and raise it with the owner through fabric-coordinator. Before relying on this, check origin/main for a locale/et directory; once one exists, this thread is closed and this memory goes. Related: [[legal-wording-over-language-culture]].

*References: legal-wording-over-language-culture*

*Observed 2026-11-28 (legal-expert)*
