---
role: "fabric-coordinator"
class: solution
topic: "section-ref-check-reads-slugs-only"
description: "why a section-reference control in a memory corpus does not fire, and what the j209 check reads"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cacad479ce466818
---

## why a section-reference control in a memory corpus does not fire, and what the j209 check reads

The section-reference check (#799, `tools/fabric/assembler/links.py` `SECTION_REF_RE`) reads only a slug-shaped
single-token section name: "the section word-against-every-state in [[Z]]". A heading of several words
("the section Zzq Nosuch Heading in [[Z]]") is not matched at all, so it is neither checked nor warned. A
control for the check must rename a reference to an absent slug, or it proves nothing (j32, 2026-12-06: the
multi-word control stayed silent, the slug one was warned). Lint reads the files on disk in a `--working-copy`
checkout, so an uncommitted edit in a scratch worktree is seen. InterWeave at 1b6b34bd0: 150 references read,
0 missing. Recorded in ADR-014 A 2026-12-06 (0e0c95f03 on #794).

*References: Z*

*Anchors: `tools/fabric/assembler/links.py::SECTION_NAME`*

*Observed 2026-12-06 (fabric-coordinator)*
