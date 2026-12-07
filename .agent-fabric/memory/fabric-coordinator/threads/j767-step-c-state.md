---
role: "fabric-coordinator"
class: threads
topic: "j767-step-c-state"
description: "ADR-045 split status on 2026-12-05: step B landed 11-22, step C dry-run proven and owner-approved, waits on #793 (precondition 7) and #795; step D waits on OPERATOR_DEPLOY_KEY and j1119"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2dccd6a3537b8874
---

## ADR-045 split status on 2026-12-05: step B landed 11-22, step C dry-run proven and owner-approved, waits on #793 (precondition 7) and #795; step D waits on OPERATOR_DEPLOY_KEY and j1119

State on 2026-12-05 (j767):
- Step B landed 2026-11-22 (79cdac314).
- blueteam-fabric has had its own `main` since 11-18 (`legal/`, `.agent-fabric/`). So step C lands as an
  unrelated-history merge in one PR there, not as `main`.
- The filter callback is in move-plan §3 step C. Dry run at 3876ffb45: deterministic (tip 6a002a30), tree
  equals `main:operator`, and `merge-tree` is clean. Recorded in
  operator/docs/live-checks/2026-12-05-step-c-filter-dry-run.md.
- Owner's word, 2026-12-05: "Yes, after precond. 7" for the step C PR, which is past refuse_over. Job j1283
  (blueteam-fabric) is blocked on #793 (python-dev-03's j224, precondition 7: the shell readers take the
  engine's operator/ first) and on #795 (the plan text).
- Step D: the owner said "I'll add it myself" for OPERATOR_DEPLOY_KEY. Both secret lists were empty on
  12-05. Also still to do: j1119 (the CI signing step), deciding how the engine pin moves, and j1068.

How to apply:
- The job-copy guard refuses even a scratch `git merge` outside the job's copy. Use
  `git merge-tree --write-tree` for read-only trials.
- Re-running the filter at step D extends the same history. Related: [[j1021-step-b-move-handoff]],
  [[adr-045-move-owner-answers]].

*References: adr-045-move-owner-answers, j1021-step-b-move-handoff*

*Observed 2026-12-05 (fabric-coordinator)*
