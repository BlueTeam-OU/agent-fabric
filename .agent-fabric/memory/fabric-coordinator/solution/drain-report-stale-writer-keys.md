---
role: "fabric-coordinator"
class: solution
topic: "drain-report-stale-writer-keys"
description: "a project's last-drain-report.json keeps section_writers keys for slices or headings that are gone"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 51a33547b6c118b3
---

## a project's last-drain-report.json keeps section_writers keys for slices or headings that are gone

Two causes, measured on interweave origin/main 2026-12-04:

1. The merge's prune (`still_there` in report.py, and the re-home merge's
   lambda) accepts a key if its path exists under the project's working
   copy OR the fabric root. A project key under `.agent-fabric/` whose
   slice was deleted survives when agent-fabric's own `.agent-fabric/`
   has a file at the same relative path (interweave's deleted
   `workflow/cold-read-on-sonnet.md`, deleted in interweave e364089b1).
2. The prune checks the path only, never the heading: a section removed
   by hand, or by a supersede that does not call `retire_writers`, keeps
   its key (five old headings from the -2 topics, see
   [[assembler-no-cue-rewrite-goes-dash-2]]).

Not stale, though `git ls-tree` says so: the `memory/domains/...` keys
resolve in a fabric checkout's filesystem. Check with the filesystem.

The fix was contracted to python-dev-04 with its j184 (REQUEST 01a241f0,
my j23). After it merges, re-check interweave's report after a drain.

*References: assembler-no-cue-rewrite-goes-dash-2*

*Anchors: `tools/fabric/assembler/report.py::still_there`, `tools/fabric/assembler/slices.py::merge_reports`*

*Observed 2026-12-04 (fabric-coordinator)*
