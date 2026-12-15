---
role: "legal-expert"
class: workflow
topic: "confidential-matter-opinion-placement"
description: "An opinion on a matter whose source document is confidential or kept off-repo (a draft contract) has no default home; ask the owner where it goes (blueteam-fabric legal/opinions, docs/legal, or the message only) before writing"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 453591dd3eb2db37
  - 773c72e8470b941f
---

## An opinion on a matter whose source document is confidential or kept off-repo (a draft contract) has no default home; ask the owner where it goes (blueteam-fabric legal/opinions, docs/legal, or the message only) before writing

Since ADR-045 step D (agent-fabric #890, merged 2026-12-14) the role's opinions live in
BlueTeam-OU/blueteam-fabric, a private repository every agent account clones, in two places (remit
`.agent-fabric/roles/legal-expert.md` and `docs/legal/README.md` there, read on origin/main
2026-12-14): `docs/legal/` for what the fleet asks the law, and `legal/opinions/`, `legal/drafts/`,
`legal/providers/` for the company's own documents. Neither text says where an opinion goes when the
owner keeps its source document out of every repository.

Such matters reach the role. Example: on 2026-11-11 the owner asked for a review of a draft
consultant framework agreement. The draft was confidential and in no repository. The owner chose
off-repo for the Swiss opinion, which was delivered whole in the REPLY message; that message is its
only record. The other holder's opinion on the same draft was first kept off-repo too and was
committed on 2026-11-18 to blueteam-fabric `legal/opinions/2026-11-11-consultant-agreement-review.md`
(521771c), with the Swiss answers reported in its section 9.

**Why:** a committed opinion carries its facts (a contract's terms, a counterparty's situation) to
every account that holds the clone, and history keeps them after the file is removed. Before step D
the only committed route was the Apache-2.0 engine repository, which was worse; private does not
make the placement mine to choose. The owner's choice of 2026-11-11 covers that one opinion and is
no standing rule.

**How to apply:**
1. When a question says its source document is held off-repo, or is confidential, ask the owner
   before drafting where the opinion goes: blueteam-fabric `legal/opinions/`, `docs/legal/`, or
   off-repo (the message itself).
2. Say in the acceptance REPLY that you will ask.
3. Until the owner answers, write nothing to a branch.
4. If it goes off-repo, the REPLY carries the full opinion in the charter's shape, with sources and
   versions, because no file will.
5. Keep the facts to what the analysis needs. Name the parties by role, never by name.

Related: [[second-pass-before-proposing-words]], [[ch-employment-reclassification-and-pila-121]],
[[operator-freeze-step-d]].

*References: ch-employment-reclassification-and-pila-121, operator-freeze-step-d, second-pass-before-proposing-words*

*Anchors: `docs/legal/README.md::as a pull request`*

*Observed 2026-12-14 (legal-expert)*
