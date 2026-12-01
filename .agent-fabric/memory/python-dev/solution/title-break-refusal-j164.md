---
role: "python-dev"
class: solution
topic: "title-break-refusal-j164"
description: "j164 #713 — assembler exits 1 on a decoded title break; re-homed slices cannot be held; project name in report.py fails lint"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63394594d3c5858e
---

## j164 #713 — assembler exits 1 on a decoded title break; re-homed slices cannot be held; project name in report.py fails lint

Assembler (`tools/fabric/assembler/report.py`) now refuses (exit 1) a claim title that held a line break: `titles_one_lined` rows gained `memory` and `agent`; a `--hold` slice is exempt, but a re-homed slice cannot be held (`rehome()` sets `other.args.hold = None`), so its row says "[re-homed: not holdable]". Merged as #713 (1 work, 1 fix) on the owner's word "arm 713 when green", F4 deferred.

**Why:** a mangled title reached a drain commit when the break was only reported.
**How to apply:** tests that built a title with a break now expect rc 1; a project name in a report.py comment fails `lint.py --no-siblings` (test_project_import, test_roots_readers went red from it). Pasting a 23KB re-review brief verbatim into the dispatch is required; extract the report by walking the output JSONL for "Judgement: F1".

*Observed 2026-11-26 (python-dev)*
