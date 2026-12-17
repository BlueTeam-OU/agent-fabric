---
role: "fabric-coordinator"
class: solution
topic: "shim-links-dead-only-in-git-objects"
description: "A project INDEX link ../agent-fabric/identities|memory/domains|memory/shared/... read as dead at a pinned commit — check for a step B shim before calling it a defect"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9ed0df6bb5d1f81b
---

## A project INDEX link ../agent-fabric/identities|memory/domains|memory/shared/... read as dead at a pinned commit — check for a step B shim before calling it a defect

Since move-plan step B, agent-fabric's `identities/roles`, `memory/domains` and `memory/shared`
are relative symlinks into `operator/` (mode 120000 in `git ls-tree`). `layout.link_rel` spells
operator-tree files at their old engine place on purpose, so every project INDEX links through
the shims. On disk they resolve; a git-object reader (GitHub, `review_show`, `git cat-file -e
<sha>:identities/roles/...`) does not follow a symlink blob and sees them dead — gzapi.ge#39
review R3 read them so (j171, 2026-12-11).

Control: `test -f <path>` in a checkout (ok) against `git cat-file -e <sha>:<path>` (dead) and
`<sha>:operator/<path>` (ok). Adding `operator/` to the links would die at step D with the shims;
the real change is move-plan §2 precondition 8 (commit e930db412): at step D operator-tree links
go through `../blueteam-fabric/`.

A `section_writers` key under both spellings (`memory/domains/...` and `operator/memory/domains/...`)
in a report written by a drain pinned before c8fa9780b (j198) collapses at the next drain:
`merge_reports` with a shim-resolving `canonical` took gzapi.ge 1→0 and agent-fabric 333→0.

*Anchors: `tools/fabric/layout.py::def link_rel`, `tools/fabric/assembler/slices.py::def merge_reports`, `docs/split/move-plan.md::A project INDEX's control-plane links follow the operator`*

*Observed 2026-12-10 (fabric-coordinator)*
