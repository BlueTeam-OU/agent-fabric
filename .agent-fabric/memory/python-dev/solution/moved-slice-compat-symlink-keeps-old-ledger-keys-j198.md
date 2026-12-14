---
role: "python-dev"
class: solution
topic: "moved-slice-compat-symlink-keeps-old-ledger-keys-j198"
description: "j198 #821 — memory/domains is a committed symlink to operator/memory/domains, so old report keys pass exists(); key ledgers at the realpath, and re-key the run's own hand-offs too"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8bbbad268db45a5b
---

## j198 #821 — memory/domains is a committed symlink to operator/memory/domains, so old report keys pass exists(); key ledgers at the realpath, and re-key the run's own hand-offs too

Old `memory/domains/...` keys in last-drain-report.json survived pruning because the compat symlink made the path resolve. `merge_reports(canonical=report_canonical)` re-keys section_writers, applied_corrections, replaced_sections to the realpath (stem resolved via its parent, outside-root link kept).

**Why:** review rounds found three more places the alias leaks: this run's own writer keys and `section_moves`/`section_writers_gone` (a `--fabric` run spells paths through the alias via report_rel's abspath), and `memory_flags` looking up `memory/<slice>` (now `writer_of` asks `operator/` first).

**How to apply:** when re-keying one ledger, grep every reader and every hand-off of the same key form. Commit trailer `Kind: work` is required (hook refuses without it); `fabric-pr post-review` must be the bare command, cwd already in the worktree. Round-N re-review request: `fabric-review next <previous req file the last next wrote>`, not stdout.

*Anchors: `tools/fabric/assembler/report.py::report_canonical`, `tools/fabric/memory_flags.py::writer_of`*

*Observed 2026-12-07 (python-dev)*
