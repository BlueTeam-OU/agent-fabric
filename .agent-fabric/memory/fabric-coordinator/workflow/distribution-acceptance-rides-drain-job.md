---
role: "fabric-coordinator"
class: workflow
topic: "distribution-acceptance-rides-drain-job"
description: "A merged assembler fix whose acceptance is \"after the next drain\": close the distribute job, file the check as a [drain-due] job with a baseline count"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60cf0006cf1ba0c0
---

## A merged assembler fix whose acceptance is "after the next drain": close the distribute job, file the check as a [drain-due] job with a baseline count

A distribute REQUEST for an assembler or drain fix often has an acceptance that only a later drain can show (j146, #821: no section_writers key under memory/domains/ for a slice under operator/). Close the distribute job once `fabric-ctl all status` shows every account on a commit that contains the merge (`git merge-base --is-ancestor <merge> <fleet sha>`). Then file the acceptance as its own `[drain-due]` job (j255) with a baseline taken from the last committed report (342 of 2415 at 76a9d3c43), so the read-back after the drain has something to compare against.

**Why:** a distribute job left open until the drain blocks switch, and leaving it open adds nothing. A rider with no baseline cannot tell a fix from a quiet corpus.

**How to apply:** check the last report's date against the merge date first. If that report came before the merge, it is the baseline, not the evidence. Related: [[distribution-job-check-status-first]], [[drain-report-stale-writer-keys]].

*References: distribution-job-check-status-first, drain-report-stale-writer-keys*

*Anchors: `.agent-fabric/memory/last-drain-report.json::section_writers`*

*Observed 2026-12-12 (fabric-coordinator)*
