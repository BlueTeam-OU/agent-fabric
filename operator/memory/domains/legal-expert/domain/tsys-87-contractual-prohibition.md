---
role: "legal-expert"
class: domain
topic: "tsys-87-contractual-prohibition"
description: "TsÜS § 87 voids a transaction only for a statutory prohibition whose purpose is nullity; a contractual prohibition (e.g. a provider's programme terms) does not void a promise to a third party"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 949f1860d9a72fd9
---

## TsÜS § 87 voids a transaction only for a statutory prohibition whose purpose is nullity; a contractual prohibition (e.g. a provider's programme terms) does not void a promise to a third party

TsÜS § 87 "Seadusega vastuolus olev tehing" (read 2026-11-18 from Riigi Teataja, terviktekst in force from 01.01.2025, RT I, 31.12.2024, 48, "hetkel kehtiv"): "Seadusest tuleneva keeluga vastuolus olev tehing on tühine, kui keelu mõtteks on keelu rikkumise korral tuua kaasa tehingu tühisus, eelkõige juhul, kui seaduses on sätestatud, et teatud tagajärg ei tohi saabuda."

So nullity needs (a) a prohibition arising from a statute and (b) a purpose of that prohibition to void the transaction. A prohibition in a contract, such as Anthropic's CPN Services Program Guide forbidding incentive pass-through, is neither, so a promise to a consultant that breaches it stays valid: the company is bound to the consultant and in breach towards the provider.

Used for the j23 consultant agreement opinion, 4.1a (blueteam-fabric legal/opinions). It replaces the opinion's "TsÜS § 87, not read, unverified" marking; folded 2026-11-18 as commit 87a3cf3 on develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents. See [[consultant-agreement-review-2026-11]].

*References: consultant-agreement-review-2026-11*

*Observed 2026-11-18 (legal-expert)*
