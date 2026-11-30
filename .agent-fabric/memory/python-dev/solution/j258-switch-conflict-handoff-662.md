---
role: "python-dev"
class: solution
topic: "j258-switch-conflict-handoff-662"
description: "j258 (#662) switch hands a conflicting origin/main merge to the fresh session; MergeConflict, Choice.conflict/merge_with, review rounds, what carried"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 18e74eb1bd3a5ab8
---

## j258 (#662) switch hands a conflicting origin/main merge to the fresh session; MergeConflict, Choice.conflict/merge_with, review rounds, what carried

`fabric-jobs switch` no longer refuses when origin/<default> conflicts with the next job's branch: `bring_up_to_date` aborts the merge and raises `MergeConflict(Refused)` (path, ref); `_up_to_date` turns it into `Choice(conflict=…, merge_with="origin/<default>")`; `switch_job` starts the job, forces fresh (`reason: "conflict"`) and prints the ref, worktree and `fabric-fresh --job`. An abort that fails stays a plain refusal. PR BlueTeam-OU/agent-fabric#662 (tools/fabric/jobsparts/{branching,verbs}.py, jobs.py contract, tests/test_jobs_switch.py).

**Why it matters:** the first draft hardcoded `origin/main` in the printed merge (a registered project's default is master), and the conflict clause sat last in the log note, where the launcher's 400-character cut (job's last note in the fresh prompt) loses it; the first test passed with the forced-fresh branch deleted because the session had worked a job.

**How to apply:** a test of a "forced" verdict needs the case where the unforced one differs (never-worked session standing inside the copy); mutate the exact branch. Two blind reviews: P2 ref name, P3 docs/tests/log order; none P1. ADR-037 rule 10 step 3 ("no job starts behind the default") is the coordinator's to amend. Unrelated: tests/test_gzcoord_transport.py was red on origin/main 60f61888 (OBSERVATION sent). Bundling j259-j261 onto #662 planned; review waits for the final head.

*Anchors: `tools/fabric/jobsparts/branching.py::MergeConflict`, `tools/fabric/jobsparts/verbs.py::merge_with`*

*Observed 2026-11-19 (python-dev)*
