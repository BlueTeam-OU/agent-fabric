---
role: "fabric-coordinator"
class: workflow
topic: "hygiene-widening-needs-source-rewrite"
description: "Before widening a project's hygiene pattern, find the slices the wider pattern hits; the assembler redacts only at intake, so those need a source-memory rewrite first or lint goes red"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 363863a9170f2f10
---

## Before widening a project's hygiene pattern, find the slices the wider pattern hits; the assembler redacts only at intake, so those need a source-memory rewrite first or lint goes red

The assembler applies hygiene only when a claim enters a drain
(`tools/fabric/assembler/intake.py`, `hygiene_substitute`). An unchanged source memory is not
re-harvested, so a widened pattern never rewrites a slice that is already distilled. Lint holds
committed slices to every project's list, so landing the wider pattern first turns lint red on
every host with that project as a sibling.

Seen 2026-12-12 (j78): gzapp's `\bkutaisi\b` missed "K'ut'aisi". It appears only in the
language-culture domain slice `ka-romanisation-without-apostrophes` (heading and description) and
in the INDEX copies in agent-fabric and InterWeave, and only with an ASCII apostrophe. The
candidate `\bk['’ʼ‘ʻ`]?u['’ʼ‘ʻ`]?t['’ʼ‘ʻ`]?aisi\b` (flags i) matches every apostrophe position
and leaves `kutaisi-mayor`, `kutaisi-shop-transit` and `Kutaisis` exactly as they are today.

Second leak, found by language-culture-ge 12-12: the Latin-only entry never fires on the
city's Georgian-script stem (in two gzapp flutter-dev solution slices by flutter-dev-01 and five
language-culture-ge memories). A Georgian entry matches the bare stem: `\b` around Georgian
letters is unreliable across readers (ASCII-only in JavaScript). Rewrites asked 12-12 (REQUEST
01a26830 to flutter-dev-01; language-culture-ge agreed). A source memory's merge_target holding
the old spelling is safe: lint reads slices only, the replaced heading is substituted
(assembler/shapes.py); the old key stays in last-drain-report.json, which lint does not read.

**How to apply:** first grep the variant across all corpora. Then send a REQUEST to the slice
owner to rewrite its memory with `merge_target` set to the stale heading (REQUEST 01a267f6 to
language-culture-ge). Drain, and only then land the wider pattern. Related:
[[same-evidence-new-topic-duplicate]], [[merge-target-is-role-scoped]].

*References: merge-target-is-role-scoped, same-evidence-new-topic-duplicate*

*Anchors: `tools/fabric/assembler/intake.py::hygiene_substitute`, `gzapp:.agent-fabric/hygiene.json::city name`*

*Observed 2026-12-12 (fabric-coordinator)*
