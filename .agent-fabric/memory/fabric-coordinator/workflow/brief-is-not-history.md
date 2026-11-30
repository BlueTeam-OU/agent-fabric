---
role: "fabric-coordinator"
class: workflow
topic: "brief-is-not-history"
description: "Owner 2026-11-17: a role brief tells the agent its role; no provenance (who drafted it, from whose account, which assignment, when) in any brief"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 422a0bc166969111
---

## Owner 2026-11-17: a role brief tells the agent its role; no provenance (who drafted it, from whose account, which assignment, when) in any brief

On 2026-11-17, during #641, the owner said: "this is something that MUST not go in brief" (the accountant-ee
brief's opening "Drafted by fabric-coordinator on 2026-11-17 from the owner's request..."), then "not in this and
not in anyone agent else also", and "brief is not an history to remember who have done what BUT a brief to let
the agent understand its role". The owner kept the operative sentence that followed it: "What belongs to one
company is in that holder's addenda; holders' corrections go through their own memory to the next drain."

**Why:** the agent reads the brief at every launch, so each line spends its context. Who wrote the brief, and
when, does not help the agent do the role.

**How to apply:**
- A brief states the scope, the rules, the knowledge and the relations. Provenance goes in the front matter
  (`origin`, `distilled_at`) and in git, never in the body.
- Keep any sentence that tells the agent something operative: where the anchored version lives, where its
  corrections go, what an addendum carries.
- A date stays when it dates a fact ("read 2026-11-17"). A date goes when it dates the writing.
- A translation (locale/*/brief.md) follows its source in the locale holder's lane, through a REQUEST.

All 18 briefs were stripped on #641. Related: [[accountant-ee-role]].

*References: accountant-ee-role*

*Anchors: `identities/roles/accountant-ee/brief.md`*

*Observed 2026-11-17 (fabric-coordinator)*
