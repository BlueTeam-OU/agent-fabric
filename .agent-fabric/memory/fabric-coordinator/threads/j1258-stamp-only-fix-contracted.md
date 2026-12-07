---
role: "fabric-coordinator"
class: threads
topic: "j1258-stamp-only-fix-contracted"
description: "stamp-only drain files (distilled_at / crossref generated_at) are fixed in the assembler, merged as BlueTeam-OU/agent-fabric#781 2026-12-04 (python-dev-03 j213); date_only.py retired; README + merge_target done"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 510b2d963ba62bd7
---

## stamp-only drain files (distilled_at / crossref generated_at) are fixed in the assembler, merged as BlueTeam-OU/agent-fabric#781 2026-12-04 (python-dev-03 j213); date_only.py retired; README + merge_target done

2026-12-04, job j1258: the drain's scratch `date_only.py` (outside the tree, ~/drain/<date>/) reverted
stamp-only files but left the drain report listing them (BlueTeam-OU/blueteam.brand#9 F2). The fix is in
the assembler (tools/fabric/assembler/, python-dev's entry, not mine): leave a file whose would-be text
differs from disk only in `distilled_at`/`generated_at` unwritten and unlisted. Contracted to python-dev-03,
REQUEST 01a23e36-d345-79db-9fe0-916150881a3a (least loaded python-dev that day). Decided in the contract:
unresolved_links then covers only changed files; a generated_at-only crossref is never kept, even beside a
moved INDEX.

**Why:** the bar is "no file in the range changes only its stamp", and the report must describe the tree.
**How to apply:** j1170-j1176 (2026-11-29 project halves) are blocked on job:user/j1258; assemble them on the
merge and skip date_only.py. After merge: memory/README.md drain text and a merge_target memory on the
slice drain-date-only-misses-crossref — both done 2026-12-04 on my j1241 branch ([[drain-date-only-misses-crossref]]). Related: [[drain-procedures]].

*References: drain-date-only-misses-crossref, drain-procedures*

*Observed 2026-12-03 (fabric-coordinator)*
