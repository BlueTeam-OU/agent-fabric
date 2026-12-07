---
role: "fabric-coordinator"
class: workflow
topic: "drain-stale-sibling-hygiene-redacts"
description: "A drain half run beside a stale sibling checkout reads that sibling's old hygiene list and redacts falsely; pass --working-copy <sibling>=<checkout at its origin/main>"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapi.ge
    working_copy: gzapi.ge
derived_from:
  - 38cce78b17e08c56
---

## A drain half run beside a stale sibling checkout reads that sibling's old hygiene list and redacts falsely; pass --working-copy <sibling>=<checkout at its origin/main>

On 2026-12-04 (j1176, gzapi-org/gzapi.ge#38, drain 2026-11-29), the assembler at agent-fabric
efaa33d22 read gzapp's hygiene list from the local `~/projects/gzapp`. That checkout was 217 commits
behind origin. Its city entry lacked `scope: own`, which origin/main (5c2d3e024) has, so it redacted
"Kutaisi" five times in a gzapi.ge brand-comms slice. The run still exited 0. Re-run with
`--working-copy gzapp=<detached worktree at gzapp origin/main>`, it produced `redactions: []`, the
same as the dry run.

**Why:** the screen trusts whatever sibling checkout it finds, and nothing in the run reports that
the checkout is stale. The fabric half (#742) had seen the same false flag in lint.

**How to apply:** before a project half, fetch each sibling whose hygiene list has entries with a
scope (gzapp at least). Pass a detached worktree at its origin/main with
`--working-copy <project>=<dir>`, to the assembler and to lint alike. Read `redactions` in the report
against the dry run's. Related: [[drain-fabric-worktree-beside-projects]],
[[drain-half-lands-on-owners-word]].

*References: drain-fabric-worktree-beside-projects, drain-half-lands-on-owners-word*

*Anchors: `agent-fabric:tools/fabric/assemble.py::--working-copy`*

*Observed 2026-12-04 (fabric-coordinator)*
