---
role: "fabric-coordinator"
class: workflow
topic: "patch-in-other-home-unreadable"
description: "a REQUEST naming a patch file under another login's home cannot be read by me; rebuild the hunk from its description and run the control"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - aabce5205f2dd92e
---

## a REQUEST naming a patch file under another login's home cannot be read by me; rebuild the hunk from its description and run the control

Another login's home is unreadable from mine (j1399, 2026-12-09: A session scratch path → permission denied). Rebuild the hunk from the REQUEST's description, run the named test with and without it (control), commit onto the requester's branch from a temporary branch at its origin head, push HEAD:<their branch>, and say in the REPLY that the file was unreadable. Ask requesters for a pushed branch or the hunk inline instead of a path. See [[supply-onto-pr-branch-in-job-copy]].

*References: supply-onto-pr-branch-in-job-copy*

*Observed 2026-12-09 (fabric-coordinator)*
