---
role: "python-dev"
class: solution
topic: "derived-report-keys-are-computed-after-drop-held-and-dict-records-must-match-the-slice-exactly"
description: "Assembler report: drop_held's regexes need a trailing character after the slice key so dict records must match their slice exactly, and derived keys (oversized_by_origin) must be computed after drop_held."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8904254816a17973
---

## Assembler report: drop_held's regexes need a trailing character after the slice key so dict records must match their slice exactly, and derived keys (oversized_by_origin) must be computed after drop_held.

- Detail lists are merged per stamp via `REPORT_LISTS`; a derived key computed before drop_held keeps entries for held slices.
- `write_shared` never checks oversized claims; `source_file` is `<frontmatter name>.md`.

*Anchors: `tools/fabric/assembler/report.py`*

*Observed 2026-12-13 (python-dev)*
