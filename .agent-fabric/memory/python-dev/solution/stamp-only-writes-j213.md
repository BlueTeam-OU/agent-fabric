---
role: "python-dev"
class: solution
topic: "stamp-only-writes-j213"
description: "j213 #781 — assembler skips stamp-only writes; run.unchanged beside run.written, fixture and review traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1079d059a5bfa65d
---

## j213 #781 — assembler skips stamp-only writes; run.unchanged beside run.written, fixture and review traps

#781 (j1258): `core.write_unless_stamp_only` skips a slice/INDEX/crossref whose text equals the file but for `distilled_at`/`generated_at`. `run.written` keeps its predicate meaning; `run.unchanged` + `files_changed(run)` feed the report (files, counts, unresolved_links, rehomed_files in assemble.py).

**Why:** the skip compares against the disk *now*, not the pre-run tree, so every real write earlier in a run (retire rewrite, restore_part_one move, link rewrite, removal) must discard the path from `unchanged`; round 1 found three misses.

**How to apply:**
- A fixture for "equal but for stamp" must come from an assembler run, not a hand-written file (trailing space, description, origin differ); the stamp is quoted: `distilled_at: "2026-01-01"`.
- A split-topic restore test: run 1 `[Big 850, Z 850]` --budget 500, delete grow.md, replay Z.
- A retire-then-stamp-only-write path could not be built end to end; unit-test the pairing.
- `fabric-review brief` takes a local path as repository and no `previous_findings` on a re-review; arming below 8 work commits needs the owner's `AUTHORIZES` DECISION, and `fabric-pr arm` then needs a fresh session (`fabric-jobs switch`).
- Never `git stash` for a mutation check: copy the file aside.

*Anchors: `tools/fabric/assembler/core.py::write_unless_stamp_only`, `tools/fabric/assembler/core.py::files_changed`*

*Observed 2026-12-04 (python-dev)*
