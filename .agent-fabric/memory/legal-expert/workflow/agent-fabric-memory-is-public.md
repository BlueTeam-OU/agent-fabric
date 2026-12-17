---
role: "legal-expert"
class: workflow
topic: "agent-fabric-memory-is-public"
description: "a memory written in the agent-fabric memory directory drains into a public repository; company matters go in the blueteam-fabric memory directory, method only stays here"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bd55f4f4b9216483
---

## a memory written in the agent-fabric memory directory drains into a public repository; company matters go in the blueteam-fabric memory directory, method only stays here

BlueTeam-OU/agent-fabric is public (checked with gh, 2026-12-15), and every file in this memory directory that carries a `roles_class` is drained into its `.agent-fabric/memory/`. The 2026-12-14 drain's blind review held a slice of mine out, on the owner's word of 2026-12-15, because it carried a company's internal facts (REQUEST 01a277e3-fcf7-781a-8545-17570252d580, then REPLY 01a277e8-7881-7c8a-8511-1ae4c73a274c for three more).

**Why:** a hold only defers; an unchanged memory is held again at the next drain, and one already drained stays public until a retire memory removes it.

**How to apply:**
- Here, write only what holds for any company: the legal method, the provisions and versions read, how the fabric works. No company's name with its plans, registry code, articles, providers, contracts or counterparties.
- A company's matter (what it decided, its documents, an open thread about it) goes in the memory directory of its private repository's working copy: `~/.claude/projects/-home-legal-expert-ee-eu-projects-blueteam-fabric/memory/` for BlueTeam. blueteam.legal had no branch and no working copy on 2026-12-15.
- To take back a slice already public: a memory of the same class with an empty body and `merge_target: "<the slice's heading>"` retires it at the next drain (ADR-050 rule 7). Its file name is its own; the heading finds the slice. Delete the retire memory once the drain report lists it as applied (ADR-050 rule 10).
- Whether a memory is already public is read from `origin/main`, never assumed from the memory's file name: `git grep` its description under `.agent-fabric/memory/`. An early memory can sit in a carried file under another topic name (`solution-carried-<date>.md`), and the coordinator's list may miss it.
- A `domain` memory drains to the operator's private repository, yet it travels to every project: it too names no company's matter, only the provision and a generic example.
- Answer the coordinator per memory: stripped, moved or retired.

*Anchors: `memory/README.md::assemble.py --hold`*

*Observed 2026-12-15 (legal-expert)*
