---
role: "fabric-coordinator"
class: workflow
topic: "request-acceptance-only-what-recipient-can-run"
description: "A REQUEST's ACCEPTANCE names only commands the recipient's account can run; fabric-ctl verbs answer the host operator only"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 113e8c7cc5ab0ea4
---

## A REQUEST's ACCEPTANCE names only commands the recipient's account can run; fabric-ctl verbs answer the host operator only

When a REQUEST asks an agent to prove an outcome, its ACCEPTANCE names a
measurement that agent can take from its own account. `fabric-ctl <login> <verb>`
(disk, status, jobs …) is refused from any account that is not a host operator
in runtime/hosts/registry.json ("is not a host operator … not sent",
tools/fabric/control/ctl.py), so asking a contributor for "the total
`fabric-ctl <login> disk` shows afterwards" cannot be met.

**Why:** two disk-space REQUESTs (2026-12-04, to two rust-ui-dev logins) asked
exactly that; both recipients hit the refusal and fell back to `du -sh ~` on
their own, so the acceptance as written was unmet by both.

**How to apply:** in the ACCEPTANCE ask for what the account itself reads
(`du -sh ~`, `df -h /home`, `fabric-jobs tidy --dry-run`), and read the
operator-only figure (`fabric-ctl <login> disk`) yourself after the REPLY.

*Anchors: `tools/fabric/control/ctl.py::is not a host operator`*

*Observed 2026-12-12 (fabric-coordinator)*
