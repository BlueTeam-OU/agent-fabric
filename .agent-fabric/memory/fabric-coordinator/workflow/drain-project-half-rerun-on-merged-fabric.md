---
role: "fabric-coordinator"
class: workflow
topic: "drain-project-half-rerun-on-merged-fabric"
description: "A project drain half is assembled again against the merged fabric half, in the dry run's sibling layout, because the fabric PR's review can change hygiene after the dry run"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8d8c9e010281f29a
  - faca4fe70418724b
---

## A project drain half is assembled again against the merged fabric half, in the dry run's sibling layout, because the fabric PR's review can change hygiene after the dry run

On 2026-11-19 (j962, blueteam.ee #18), the 11-18 dry run in `~/drain/2026-11-17/wt/blueteam.ee` predated the hygiene changes that review rounds of agent-fabric #658 made (4380fc33, 6b0a926). Copying the dry run's output into the project would have shipped a corpus that the merged hygiene rules had never been run over.

The layout of the run changes the report, not the slices:
- Assembling into the project's own clone under `~/projects`, with a fabric worktree in the scratchpad, gave byte-identical slices.
- But `last-drain-report.json` differed. `assembled_without_hygiene` listed every project whose hygiene file sits beside the fabric (gzapp and others). `unresolved_links` said "no such topic" where the target is in a sibling corpus (`interweave` under `wt/`, not `InterWeave` under `~/projects`).

**How to apply:** once the fabric half has merged, reset `wt/<project>` and assemble again from `~/projects/agent-fabric` at the merge commit. `--working-copy` is `wt/<project>`, so siblings resolve as in the fabric half. Then rsync `.agent-fabric/` into the job's clone, with nothing reverted by hand: since #781 the assembler writes no stamp-only file ([[drain-date-only-misses-crossref]]). Diff the result against the dry run, and say what differs in the commit message. Related: [[drain-project-half-excludes-coordinator-bundle]], [[drain-procedures]].

*References: drain-date-only-misses-crossref, drain-procedures, drain-project-half-excludes-coordinator-bundle*

*Anchors: `tools/fabric/assemble.py::--allow-missing-hygiene`*

*Observed 2026-12-04 (fabric-coordinator)*
