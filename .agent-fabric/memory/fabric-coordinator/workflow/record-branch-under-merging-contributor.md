---
role: "fabric-coordinator"
class: workflow
topic: "record-branch-under-merging-contributor"
description: "a record whose reader python-dev builds — push the ADR commit on my branch and have python-dev start its PR from it, so rule and reader land together"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3edcb34873cf9727
---

## a record whose reader python-dev builds — push the ADR commit on my branch and have python-dev start its PR from it, so rule and reader land together

When an ADR amendment's code is a merging contributor's (python-dev, `merges: true`), a lone record commit can never reach
my arming minimum. Instead I commit the record on my own pushed branch and the REQUEST tells the holder to start its branch
from that commit; its PR then carries rule and reader, and it opens, reviews and merges it. First used j1319, 2026-12-07:
ADR-065 §5 r4 / ADR-057 r10 amendment cecc26a8 on develop-qzapp/user/feat/j1319-imported-paths-covered, REQUEST 01a24fe9 to
python-dev-01. After it merges, delete my branch (it is then on main). Related: [[next-work-rides-the-open-pr]].

*References: next-work-rides-the-open-pr*

*Anchors: `policies/authority.json::merges`*

*Observed 2026-12-07 (fabric-coordinator)*
