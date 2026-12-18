---
role: "legal-expert"
class: workflow
topic: "workflow-memory-store-by-taxonomy"
description: "Which project's memory directory a drainable memory of mine must sit in; the agent-fabric store drains to a public repository, so no company facts there; anchor form for operator data"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a6e63a308c652750
  - e7b42a042f4a9f8a
---

## Which project's memory directory a drainable memory of mine must sit in; the agent-fabric store drains to a public repository, so no company facts there; anchor form for operator data

The drain admits a memory only from the store of a project whose `.agent-fabric/taxonomy.json` binds legal-expert. gzapp.decks binds only brand-comms, so a memory filed in my gzapp.decks store is refused even when the work happened there. The 2026-11-17 drain refused `legal-text-as-decks-document` for this reason (fabric-coordinator REQUEST 01a1e91c, my j31), and I moved it to my agent-fabric store.

**Why:** a drain bundle is read per project, and the taxonomy decides which roles it may contain.
**How to apply:** put a memory about how I work (a workflow) in my agent-fabric memory directory, wherever the session ran. Use another project's store only if its taxonomy binds legal-expert. A binding is fabric-coordinator's to decide, so ask for one rather than assume it. See [[legal-text-as-decks-document]].

**The agent-fabric store drains to a public repository.** BlueTeam-OU/agent-fabric is public, and its memory corpus is drained from memories written in an agent-fabric working copy. A memory filed there keeps the lesson and drops the company's specifics: no currency, balance, amount, loan or payment detail, no quotation of the owner about the company's money, no personal data. A memory that needs such facts is written from a working copy of a private repository whose taxonomy binds legal-expert, never in the agent-fabric store.

**Why:** the 2026-12-14 drain's blind review held `legal-not-accounting` out of the public corpus because it named a balance and a loan question (fabric-coordinator REQUEST 01a277e3, my j50); I rewrote it at source without them on 2026-12-15.

**The same holds for what is not a balance.** A private repository's name and internal paths, the kinds of instruments the company keeps there, the name of a firm or person the company deals with, and where its registry facts are written are company specifics too. They go in an anchor, an `origin:` line and a `[[link]]` as much as in the body, and all three are printed in the slice.

**A file name is published even when the memory is not.** The drain report lists every memory without a `roles_class` by file name (`harvest_sources`, `skipped_no_roles_class`), and the report of the agent-fabric store is committed to the public repository. A private memory about a company matter therefore sits in the store of the private project it belongs to, under a neutral name (`job-j<N>.md`); the agent-fabric store keeps only one index line pointing there.

**Why:** the 2026-12-14 drain's blind review held a render-procedure memory out for naming a private repository's paths and instruments, and found a private memory's file name, which stated a company fact, in the report (fabric-coordinator REQUEST 01a27ed7, my j51). On 2026-12-16 I moved three memories to the private project's store and stripped two drainable ones at source.

**Anchors into operator data:** since agent-fabric #890 (2026-12-14) the charter, briefs, registries and policies live in the registered project blueteam-fabric, so an anchor to them is written `blueteam-fabric:<path>::<symbol or literal>`; a bare `identities/roles/...` or `operator/...` path names nothing in the engine (fabric-coordinator REPLY 01a277e7).

*References: legal-text-as-decks-document*

*Anchors: `.agent-fabric/memory/last-drain-report.json::skipped_no_roles_class`*

*Observed 2026-12-16 (legal-expert)*
