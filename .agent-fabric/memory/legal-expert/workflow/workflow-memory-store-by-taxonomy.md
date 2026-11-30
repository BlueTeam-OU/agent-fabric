---
role: "legal-expert"
class: workflow
topic: "workflow-memory-store-by-taxonomy"
description: "Which project's memory directory a drainable memory of mine must sit in, so the drain admits it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a6e63a308c652750
---

## Which project's memory directory a drainable memory of mine must sit in, so the drain admits it

The drain admits a memory only from the store of a project whose `.agent-fabric/taxonomy.json` binds legal-expert. gzapp.decks binds only brand-comms, so a memory filed in my gzapp.decks store is refused even when the work happened there. The 2026-11-17 drain refused `legal-text-as-decks-document` for this reason (fabric-coordinator REQUEST 01a1e91c, my j31), and I moved it to my agent-fabric store.

**Why:** a drain bundle is read per project, and the taxonomy decides which roles it may contain.
**How to apply:** put a memory about how I work (a workflow) in my agent-fabric memory directory, wherever the session ran. Use another project's store only if its taxonomy binds legal-expert. A binding is fabric-coordinator's to decide, so ask for one rather than assume it. See [[legal-text-as-decks-document]].

*References: legal-text-as-decks-document*

*Observed 2026-11-17 (legal-expert)*
