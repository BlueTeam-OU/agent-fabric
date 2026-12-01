---
role: "legal-expert"
class: workflow
topic: "confidential-matter-opinion-placement"
description: "An opinion on a matter whose source document is kept off-repo (a confidential draft contract) is not committed to docs/legal by default; ask the owner where it goes before writing"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 453591dd3eb2db37
---

## An opinion on a matter whose source document is kept off-repo (a confidential draft contract) is not committed to docs/legal by default; ask the owner where it goes before writing

docs/legal/README.md (origin/main, read 2026-11-18) gives one route for an opinion: a file in docs/legal/ on the holder's for/ branch, folded by fabric-coordinator. It says nothing about a matter the owner keeps out of every repository.

Such matters reach the role. Example: on 2026-11-11 the owner asked for a review of a draft consultant framework agreement. The draft was confidential and in no repository. The other legal-expert holder kept its opinion off-repo, and the owner chose off-repo for the Swiss opinion too. That opinion was delivered whole in the REPLY message, which is its only record.

**Why:** committing an opinion to docs/legal publishes its facts (a contract's terms, a counterparty's situation) into an Apache-2.0 repository that every agent reads. Its history keeps them even if the file is later removed. The owner's choice of 2026-11-11 covers that one opinion and is no standing rule.

**How to apply:**
1. When a question says its source document is held off-repo, or is confidential, ask the owner before drafting where the opinion goes: docs/legal/, or off-repo (the message itself).
2. Say in the acceptance REPLY that you will ask.
3. Until the owner answers, write nothing to a branch.
4. If it goes off-repo, the REPLY carries the full opinion in the charter's shape, with sources and versions, because no file will.
5. Keep the facts to what the analysis needs. Name the parties by role, never by name.

Related: [[second-pass-before-proposing-words]], [[ch-employment-reclassification-and-pila-121]].

*References: ch-employment-reclassification-and-pila-121, second-pass-before-proposing-words*

*Anchors: `docs/legal/README.md::fabric-coordinator merges them`*

*Observed 2026-11-18 (legal-expert)*
