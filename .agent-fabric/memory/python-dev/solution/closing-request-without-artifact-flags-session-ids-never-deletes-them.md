---
role: "python-dev"
class: solution
topic: "closing-request-without-artifact-flags-session-ids-never-deletes-them"
description: Closing a request job as done with no artifact must keep its session ids and flag them unfenced (guard readers skip flagged entries, switch still reads the bare id); deleting the ids makes switch skip settle and the reply window.
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4ac946ea6ebe73f7
---

## Closing a request job as done with no artifact must keep its session ids and flag them unfenced (guard readers skip flagged entries, switch still reads the bare id); deleting the ids makes switch skip settle and the reply window.

The never-list guard reads session ids in job logs as "worked". The fix belongs in the reader/writer under tools/fabric, not the guard: `work/lifecycle.py` keeps ids but flags entries `unfenced`; `records.session_worked` (guard and `decide`) skips flagged entries; `verbs.last_worked` / `session_start` read the bare id so `switch` still settles the job.

Test recipe: an in-process transition needs `by_path.load_package("fabric_work", tools/fabric/work)` and a `Proof(job, seal(job), held={need:[..]})`; `jobs.py` does not expose `work`. `fabric-jobs pause` refuses without a branch; use `block ... owner: x` to set an active job aside in a scratch world.

*Anchors: `tools/fabric/work/lifecycle.py::unworked`, `tools/fabric/jobsparts/records.py::unfenced`*

*Observed 2026-12-13 (python-dev)*
