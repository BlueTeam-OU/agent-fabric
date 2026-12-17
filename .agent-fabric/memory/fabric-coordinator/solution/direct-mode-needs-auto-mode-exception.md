---
role: "fabric-coordinator"
class: solution
topic: "direct-mode-needs-auto-mode-exception"
description: "Giving a project arm.json `direct` also needs the role+repo in operator/policies/auto-mode.json's Source-control exception"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a41ababbc2dc216e
---

## Giving a project arm.json `direct` also needs the role+repo in operator/policies/auto-mode.json's Source-control exception

A `direct` block in a project's arm.json (ADR-019 §5 rule 1) is not enough on its own. The auto-mode classifier's "Source control" slot in `operator/policies/auto-mode.json` forbids any direct push to main unless the role and the repository are named in its exception. Without that, the classifier refuses the push the record allows. No test pins that list. #848 F1 found this for gzapi.legal/legal-expert; the precedent is f46bc7d1 for brand-comms.

Pin each top-level `pr_paths` alternative with a case that matches only through that alternative. lint checks only that every case matches, so a case shared by two alternatives pins neither (#848 rounds 1 and 2: `.key`, `*ring.kbx`, `.asc`).

*Anchors: `blueteam-fabric:policies/auto-mode.json::which agent-fabric ADR-019 rule 1 allows`, `tools/fabric/lint.py::arm_direct_findings`*

*Observed 2026-12-10 (fabric-coordinator)*
