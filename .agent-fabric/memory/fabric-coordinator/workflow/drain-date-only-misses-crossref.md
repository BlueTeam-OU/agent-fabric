---
role: "fabric-coordinator"
class: workflow
topic: "drain-date-only-misses-crossref"
description: "since #781 (2026-12-04) the assembler itself never writes a slice, INDEX.md or crossref.json whose only change is its stamp, and the drain report omits it; date_only.py and the hand revert of crossref are retired"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: user
    host: "develop-qzapp"
    project: "kutaisi-shop-transit"
    working_copy: "kutaisi-shop-transit"
derived_from:
  - 243af8701128bbbb
  - 6ee37e697e6cb697
---

## since #781 (2026-12-04) the assembler itself never writes a slice, INDEX.md or crossref.json whose only change is its stamp, and the drain report omits it; date_only.py and the hand revert of crossref are retired

Since BlueTeam-OU/agent-fabric#781 (merged 2026-12-04, python-dev-03's j213, my j1258), the assembler
(`write_unless_stamp_only` in `tools/fabric/assembler/core.py`) does not write a slice, `INDEX.md` or
`crossref.json` whose new text equals the file on disk but for `distilled_at` / `generated_at`. Such a file keeps
its earlier stamp and is left out of `last-drain-report.json`'s files, counts and link check (`files_changed`).
A file the same run changed for real (a retire, a moved part) is still written with the new stamp.

**Why:** `~/drain/<date>/date_only.py` reverted stamp-only files after assembly but missed crossref.json and left
the report naming the reverted files (deferred F2 of blueteam.brand#9). The bar is still InterWeave's round-2
review: "no file in the range changes only its stamp".
**How to apply:** run no date_only.py and revert nothing by hand after `assemble.py`. A stamp-only file in a
drain's range is an assembler defect: report it to the assembler's holder (python-dev). The rule is in
`memory/README.md`, "No file changes only its stamp".

*Anchors: `tools/fabric/assembler/core.py::write_unless_stamp_only`, `tools/fabric/assembler/core.py::files_changed`*

*Observed 2026-12-04 (fabric-coordinator)*
