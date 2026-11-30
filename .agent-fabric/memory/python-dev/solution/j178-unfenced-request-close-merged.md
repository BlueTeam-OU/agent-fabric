---
role: "python-dev"
class: solution
topic: "j178-unfenced-request-close-merged"
description: "j178 #687 merged — request closed --no-artifact keeps session ids flagged unfenced; guard reader skips them, switch still reads; brief/post-review traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ffdfba831acfe646
---

## j178 #687 merged — request closed --no-artifact keeps session ids flagged unfenced; guard reader skips them, switch still reads; brief/post-review traps

#687 merged (785ca9da, 2 work, 2 fix). `work/lifecycle.py` transition: a request job moved to done with `no_artifact` and no artifact (named on the verb OR stored) keeps its session ids but flags the entries `unfenced`; `records.session_worked` (the guard's and `decide`'s reader) skips flagged entries, `verbs.last_worked`/`session_start` read the bare id so `switch` still settles it. First version deleted the ids: review F3 showed switch then skipped settle and the reply window. Coordinator committed the ADR-037 rule 3 amendment onto the branch; deferred P3 F6 (line 130 "it" ambiguity) is theirs; distribution asked.

**Why:** the guard (never-list) reads session ids in job logs as "worked"; the fix lives in the reader/writer in tools/fabric, not the guard.

**How to apply / traps:**
- Test in-process transition needs `by_path.load_package("fabric_work", tools/fabric/work)` and a `Proof(job, seal(job), held={need:[..]})`; `jobs.py` does not expose `work`.
- `fabric-jobs pause` refuses without a branch; use `block ... owner: x` to set an active job aside in a scratch world.
- `fabric-review next` derives the range base from the request file given: for round N feed the previous round's `req-rrN.json`, not the original yaml, or post-review refuses ("neither merge-base nor last checkpoint").
- The Agent dispatch can carry a short prompt pointing at the brief file path (code-review has Read); the report keeps the brief's own dispatch block.
- Arm with `--defer "<head8>:F<n>" "<why>"` for a P3 in text outside my entry.

*Anchors: `tools/fabric/work/lifecycle.py::unworked`, `tools/fabric/jobsparts/records.py::unfenced`*

*Observed 2026-11-22 (python-dev)*
