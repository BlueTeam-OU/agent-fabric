---
role: "python-dev"
class: solution
topic: "assembler-outside-operator-keys-j215"
description: "j215 #872: assembler keys/joins for an operator tree outside FABRIC_ROOT; own layout copy, layout.py fenced, order of candidates"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b6305b8f5318fd07
---

## j215 #872: assembler keys/joins for an operator tree outside FABRIC_ROOT; own layout copy, layout.py fenced, order of candidates

j215 (#872, merged 2026-12-12): drain-report keys stay `operator/<path>` when AGENT_FABRIC_OPERATOR names a tree outside the engine; the pre-`operator/` spelling `memory/domains|shared|agents/...` resolves into it. Helpers live in `assembler/core.py` (`operator_outside_engine`, `report_places`, `report_candidates`, `report_files`, `report_rel`).

**Why / traps:**
- `tools/fabric/layout.py` is in python-dev's `excluding` list: the commit hook refuses it. Put helpers in the assembler, not layout.
- The assembler loads its OWN copy of layout (`assembler.core.layout`, importlib); a bare `import layout` in links.py is a different module and sees a different `FABRIC_ROOT`. Use `from assembler.core import layout`.
- `tests/test_roots_readers.py` pins that `anchorkeep.corpus_of` hands the field corpus to `memory_check.tree_of`; keep the call and correct the tree after it.
- Candidate order matters: outside-operator place, then working copy, then engine. For the fabric's own project the working copy IS the engine and its stale `operator/` copy answered first (review F2). A project's `.agent-fabric/` key is its working copy's alone.
- `assemble --fabric` forces operator == engine and intake refuses a foreign operator, so the CLI cannot yet run with a separate operator: coordinator's decision, queued with step D.
- `regress.py` of #660 is not on the host; a replay of the committed last-drain-report through old vs new merge_reports (byte-identical) stood in.
- `tests/run.sh` can wait 25 min for a cpu slot behind long cargo tests and exit 0 with no verdict; read the log for `reason=timeout`. `test_review_bash_guard_cli` CPU-spin case is red on base at load ~16.

**How to apply:** touching report keys or their joins: change `report_candidates`, test with an outside operator fixture, mutate the order and the `.agent-fabric/` early return.

*Anchors: `tools/fabric/assembler/core.py::report_candidates`*

*Observed 2026-12-12 (python-dev)*
