---
role: "fabric-coordinator"
class: rationale
topic: "accountant-ee-role"
description: "Owner 2026-11-17: new role accountant-ee, Estonian by definition (not a generic accountant + addendum); one agent per company; may file through the company's software once a person confirms"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a99883165e7dceb
---

## Owner 2026-11-17: new role accountant-ee, Estonian by definition (not a generic accountant + addendum); one agent per company; may file through the company's software once a person confirms

The owner, 2026-11-17, in the coordinator's session: "create a new role, accountant-ee ... later we will
create many agents one for each company". I proposed the legal-expert shape: a generic role, with the
jurisdiction in a holder addendum. The owner refused it. The role is `accountant-ee`. The company goes in
each holder's addenda (`holders_specialize: required`). Group "Accountants".

The owner's answers to the charter draft:
1. The payroll bullet names Tervisekassa (sick-leave certificates), Sotsiaalkindlustusamet (A1) and the
   Labour Inspectorate (posted workers).
2. "yes, it can file": filing goes through the company's own authorised software channel (e-MTA XT_MM,
   RIK Andmesild), only after a person with signing rights confirms that submission. The role never
   files in its own name or with a lent credential.

The research (three Explore passes, 2026-11-17) is distilled into
`identities/roles/accountant-ee/brief.md`, with its sources and open questions.

**How to apply:** each per-company agent needs addenda naming the company, plus a persona, a remit,
taxonomy and placement, as legal-expert-ee-eu's d1a4410d did. A company's figures never enter agent-fabric.
Related: [[legal-expert-ee-eu]], [[holder-addenda-plan]].
The first holder and its company: [[accountant-ee-blueteam-ou-holder]] (private, not drained).

*References: accountant-ee-blueteam-ou-holder, holder-addenda-plan, legal-expert-ee-eu*

*Observed 2026-11-17 (fabric-coordinator)*
