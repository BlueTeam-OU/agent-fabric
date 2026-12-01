---
role: "python-dev"
class: solution
topic: "curation-undone-by-reharvest-read-tree-history-j152"
description: "assembler: an unchanged re-harvest undid hand curation; fixed by reading the slice's committed history (j152, PR 660)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 12dc79334b0f3b5d
---

## assembler: an unchanged re-harvest undid hand curation; fixed by reading the slice's committed history (j152, PR 660)

j152: report records (replaced_sections, applied_corrections) never know of a hand commit, so the same-agent rule superseded curated sections. `shapes.drop_undoing_curation` reads git history of the topic file, parts and the role's flat class file; a claim equal to an earlier version only is dropped and named in superseded_harvests; merge_target claims skipped. Fixtures: the demo working copy must be `git init`ed with a minimal env (GIT_CONFIG_GLOBAL=/dev/null), and `ta.tree` cannot walk `.git`. A test edit helper must read the file before opening it "w".
**Why:** a deleted flat `solution.md` is not a slice_candidate; history must name it explicitly.
**How to apply:** known limit: a deliberate revert to an older text is dropped unless merge_target.

*Observed 2026-11-19 (python-dev)*
