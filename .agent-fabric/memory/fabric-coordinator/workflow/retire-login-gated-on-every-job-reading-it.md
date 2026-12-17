---
role: "fabric-coordinator"
class: workflow
topic: "retire-login-gated-on-every-job-reading-it"
description: "before retiring a test login (fabric-probe-h2), list every open job that still reads it, not only the one the request names"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - 4e84afce96b25707
---

## before retiring a test login (fabric-probe-h2), list every open job that still reads it, not only the one the request names

Retiring fabric-probe-h2 (operator-fabric-h2 j7, develop-qzapp/user's j1226) is gated by the owner's 2026-12-02 word on "the two-host tests" (j8, SPIKE-004, j1223). But on 2026-12-04, j19 (fleet hold not cleared there) and j20 (agent-file drift, code-review naming a deepseek model) were also still open and still needed that login to read it back. So the gate is every open job that names the login in `fabric-jobs list`, not only the one in the request. j7 was blocked on job:operator-fabric-h2/j8. Before starting the strip, grep the list for the login and finish or re-home those jobs first.

*Anchors: `bin/fabric-jobs`*

*Observed 2026-12-04 (fabric-coordinator)*
