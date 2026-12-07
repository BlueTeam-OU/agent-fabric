---
role: "fabric-coordinator"
class: workflow
topic: "deliver-branch-before-pr"
description: "fabric-jobs deliver on a branch with no PR yet — name the origin branch, not the commit sha"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63d2e35018bbb542
---

## fabric-jobs deliver on a branch with no PR yet — name the origin branch, not the commit sha

`fabric-jobs deliver jN <sha>` is refused ("needs an artifact that is open"): `delivered` counts only an open PR, a
branch on origin not yet on main, or a reply (`_delivered` in tools/fabric/jobsparts/settle.py); a sha is evidence
for `done` only, although the refusal's own text lists "a commit sha". With no PR yet (under the work-commit minimum),
deliver the pushed branch name (`fabric-jobs deliver jN <host>/<login>/feat/<what>`). Seen on j1213, 2026-12-02
(commit 80740a949, memory/README.md "A drop is carried", #750). The next job's work rides the same branch.

*Anchors: `tools/fabric/jobsparts/settle.py::_delivered`*

*Observed 2026-12-02 (fabric-coordinator)*
