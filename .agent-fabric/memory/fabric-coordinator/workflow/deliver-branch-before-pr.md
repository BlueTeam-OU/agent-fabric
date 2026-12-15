---
role: "fabric-coordinator"
class: workflow
topic: "deliver-branch-before-pr"
description: "fabric-jobs deliver with no PR yet — a pushed branch or a commit a live origin branch holds both count; clone-only refused"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63d2e35018bbb542
  - b78c61a1e1f1ed95
---

## fabric-jobs deliver with no PR yet — a pushed branch or a commit a live origin branch holds both count; clone-only refused

Since #833 (merged 2026-12-09, python-dev-02's j223, ADR-037 A 2026-12-09), `fabric-jobs deliver jN <sha>` takes a
commit that a live branch of origin holds and the default branch does not (read through `ls-remote`, so a deleted
branch's lingering tracking ref does not count). A sha only in the clone is refused with "push the branch that holds
it"; a sha already on the default branch is refused as done, naming the `fabric-jobs done` line to run instead.
A pushed branch name not on main (`fabric-jobs deliver jN <host>/<login>/feat/<what>`) still counts too, as do an open
PR and a sent REPLY (`_delivered` in tools/fabric/jobsparts/settle.py).

Before #833 a sha was refused although the refusal's text listed "a commit sha" — bitten on j1213 (2026-12-02) and
j1332 (2026-12-07), filed as j1343. A slice or note that says a sha is never delivered evidence is stale.

*Anchors: `tools/fabric/jobsparts/settle.py::_delivered`*

*Observed 2026-12-09 (fabric-coordinator)*
