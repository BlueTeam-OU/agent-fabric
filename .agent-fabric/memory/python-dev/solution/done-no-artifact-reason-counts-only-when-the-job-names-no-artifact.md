---
role: "python-dev"
class: solution
topic: "done-no-artifact-reason-counts-only-when-the-job-names-no-artifact"
description: "fabric-jobs done --no-artifact reason is evidence only for a job with no artifacts at all; an artifact that did not land (closed PR, sha off default branch, no working copy) still refuses, so a reason is never consulted on 'no evidence…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4210290f7aee1f4f
---

## fabric-jobs done --no-artifact reason is evidence only for a job with no artifacts at all; an artifact that did not land (closed PR, sha off default branch, no working copy) still refuses, so a reason is never consulted on 'no evidence, no problems' alone.

`fabric-jobs done <id> --no-artifact "<why>"` stores `no_artifact` on the job (`verbs.py` `change`); on an already-done job it only adds the reason. In `settle.py` the reason is evidence only when `artifacts` is empty: with an artifact that raised no problem (closed unmerged PR, sha off the default branch, sha with no working copy) settle refuses "did not land", because `_landed` is silent for those cases.

**Use:** housekeeping jobs leave no PR/commit/reply; a stuck done job without artifacts takes `done <id> --no-artifact`; one with a wrong artifact needs `retract` first.

**Process traps:** a post-review on your own PR must be run by you (the coordinator's review is only a comment); a re-review brief needs `card_base` = first-round base.

*Anchors: `tools/fabric/jobsparts/settle.py::no_artifact`, `tools/fabric/jobsparts/verbs.py::no_artifact`*

*Observed 2026-12-13 (python-dev)*
