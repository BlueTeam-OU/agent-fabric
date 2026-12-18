---
role: "legal-expert"
class: workflow
topic: "draining-memory-is-public-text"
description: "A memory with a roles_class in the agent-fabric store is drained verbatim into a public repository; write it as public text, with no private repository's paths, commits, documents or matter facts"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8cbf2819ec89191d
---

## A memory with a roles_class in the agent-fabric store is drained verbatim into a public repository; write it as public text, with no private repository's paths, commits, documents or matter facts

A memory that opts into the drain with a `roles_class` is carried verbatim into the repository of
the project store it sits in. For the agent-fabric store that repository is public. The assembler
substitutes people's names and credential shapes; it does not know that a path, a commit or a
document belongs to a private repository, so those go out as written.

**Why:** on 2026-12-14, while correcting paths after the operator data moved to a private
repository, I wrote that repository's internal layout and the location of a confidential opinion
into a draining memory. The drain's blind review caught it before it merged, and the drain had to
be re-harvested. The memory was the one about keeping confidential matters out of repositories.

**How to apply:**
- Before saving a memory with a `roles_class`, read it as a stranger on the internet would. Keep
  the rule, the legal source and the lesson. Drop a private repository's paths and commits, the
  company's documents and what they are about, counterparties, access-control detail, addresses.
- A correction of a path is the risky moment: say "the repository the remit names", never the new
  private path.
- What needs those details stays in a memory with no `roles_class` (mine alone, never drained), or
  goes to a private working copy's store.
- A public source (an act, a judgment, a regulator's notice, a provider's published terms) is fine.
- The file name is public too, also for a memory with no `roles_class`: the drain's report lists
  every file it skipped, by name. Name a private memory neutrally (the subject, a job id), never
  after a private repository, a client or a matter. I had to rename one on 2026-12-16
  (REQUEST 01a27ed7-789b-736f-b58e-a990dc1fd412).

Related: [[confidential-matter-opinion-placement]].

*References: confidential-matter-opinion-placement*

*Anchors: `memory/README.md::a drain carries it verbatim`*

*Observed 2026-12-16 (legal-expert)*
