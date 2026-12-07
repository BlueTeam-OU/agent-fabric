---
role: "fabric-coordinator"
class: workflow
topic: "dead-link-count-split-by-source"
description: "before deciding on a memory-lint dead-link count, split assembler.links rows by `in` (link vs references) and by target shape"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bebd57ce3be56850
---

## before deciding on a memory-lint dead-link count, split assembler.links rows by `in` (link vs references) and by target shape

A memory-lint dead-link count mixes two things: `[[memory]]` links and entries of drain-written `*References:*` lines,
which carry every citation kind a claim had (ADR numbers, PRs, paths), flattened by `slices.claim_block`. Until
b081c8f1e lint printed both as `[[x]]`, so j680 read gzapp's 71 References ADR entries as `[[ADR-NNN]]` links
(there were none) and proposed rewriting slices to "agent-fabric ADR-NNN" — which would have pointed at the wrong
records: all 71 were gzapp's own `docs/adr/`. Count with `unresolved_links` rows grouped by `row["in"]` and shape
first. Decision: ADR-014 rule 11 (A 2026-12-03); resolver fix requested of python-dev-04 (REQUEST 01a23e08).

**Why:** a bare ADR-NNN is its own repository's record; gzapp and agent-fabric share numbers on different subjects.
**How to apply:** any dead-link or citation count — measure the source of each row before choosing a remedy.

*Anchors: `tools/fabric/assembler/links.py::def unresolved_links`, `tools/fabric/lint_rules/slices.py::def link_warnings`*

*Observed 2026-12-03 (fabric-coordinator)*
