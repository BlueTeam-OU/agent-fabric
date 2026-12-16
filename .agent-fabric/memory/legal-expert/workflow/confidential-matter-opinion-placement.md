---
role: "legal-expert"
class: workflow
topic: "confidential-matter-opinion-placement"
description: An opinion on a matter whose source document is confidential or kept out of every repository has no default home; ask the owner where it goes (a repository, or the message only) before writing
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 345b6af731171bdb
  - 453591dd3eb2db37
---

## An opinion on a matter whose source document is confidential or kept out of every repository has no default home; ask the owner where it goes (a repository, or the message only) before writing

The role's remit gives one route for an opinion: one file per question, committed in the
repository the remit names. It says nothing about a matter whose source document the owner keeps
out of every repository.

Such matters reach the role. Once, in 2026-11, the owner asked for a review of a confidential draft
that was in no repository, and chose off-repo for the Swiss opinion: it was delivered whole in the
REPLY message, which is its only record.

**Why:** a committed opinion carries its facts (a contract's terms, a counterparty's situation) to
everyone who can read the repository, and history keeps them after the file is removed. Where the
opinion goes is the owner's choice, never the holder's default, and one choice covers that one
opinion: it is no standing rule.

**How to apply:**
1. When a question says its source document is held off-repo, or is confidential, ask the owner
   before drafting where the opinion goes: the repository the remit names, another one, or off-repo
   (the message itself).
2. Say in the acceptance REPLY that you will ask.
3. Until the owner answers, write nothing to a branch.
4. If it goes off-repo, the REPLY carries the full opinion in the charter's shape, with sources and
   versions, because no file will.
5. Keep the facts to what the analysis needs. Name the parties by role, never by name.
6. Nothing about the matter goes into a memory that drains: not the document's kind, its path, a
   commit, or where another holder's opinion was put. See [[draining-memory-is-public-text]].

Related: [[second-pass-before-proposing-words]], [[ch-employment-reclassification-and-pila-121]].

*References: ch-employment-reclassification-and-pila-121, draining-memory-is-public-text, second-pass-before-proposing-words*

*Anchors: `.agent-fabric/roles/legal-expert.md::one file per question`*

*Observed 2026-12-15 (legal-expert)*
