---
role: "fabric-coordinator"
class: workflow
topic: "rereview-range-with-main-merge-uncovers-head"
description: "a re-review whose range includes a merge of origin/main marks main's files \"not read\", and the gate then shows no review of the head (claude ✗); review origin/main..HEAD instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dbf20f989bd1f351
---

## a re-review whose range includes a merge of origin/main marks main's files "not read", and the gate then shows no review of the head (claude ✗); review origin/main..HEAD instead

2026-12-03, #769 (j841): I merged origin/main before the round-1 fix, so round 2's range (old head..new head) carried eight of
main's files. The reviewer, rightly, marked them "not read: out of scope". The re-review judged F1 and F2 fixed and found
nothing, yet `fabric-pr gate` still showed `claude ✗` on the head. A path not read keeps a review from covering the head,
and a security-boundary PR (bootstrap.py) arms only on a covered head.

**Why:** coverage is checked against every path in the range's diff, and a merge of main brings main's files into that diff.
**How to apply:** don't merge main between review rounds unless you need to. If you did, review `<origin/main>..HEAD`, which
holds only the PR's own files when main is an ancestor of the head. A fresh full review over that range covers the head.

*Anchors: `tools/fabric/review_brief.py`, `bin/fabric-pr`*

*Observed 2026-12-03 (fabric-coordinator)*
