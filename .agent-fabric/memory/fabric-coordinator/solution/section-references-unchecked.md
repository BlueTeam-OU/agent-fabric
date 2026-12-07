---
role: "fabric-coordinator"
class: solution
topic: "section-references-unchecked"
description: "slices cite \"the section(s) X in [[Z]]\" (X = a `### X` heading in Z); drain and lint check only [[Z]], not X"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d38247f792d7a1d7
---

## slices cite "the section(s) X in [[Z]]" (X = a `### X` heading in Z); drain and lint check only [[Z]], not X

A slice names another slice's section in prose: "the section X in [[Z]]", "the sections X and Y in [[Z]]", "... in this file"; X is a `### X` heading in Z. As of 2026-12-04 `tools/fabric/assembler/links.py` (unresolved_links, drain report) and `tools/fabric/lint.py` (link_warnings) resolve only [[Z]], so a section renamed or moved by a topic merge/split leaves a silent dangling reference. InterWeave's corpus held 82 such references at origin/main 2026-12-04 (after InterWeave#829). Check contracted to python-dev-02 (REQUEST 01a24202, job j32); until it lands, verify section names by hand after a merge of topics.

*References: Z*

*Anchors: `tools/fabric/assembler/links.py::def unresolved_links`, `tools/fabric/lint.py::link_warnings(`*

*Observed 2026-12-04 (fabric-coordinator)*
