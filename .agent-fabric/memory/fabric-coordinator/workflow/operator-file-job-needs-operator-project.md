---
role: "fabric-coordinator"
class: workflow
topic: "operator-file-job-needs-operator-project"
description: "a job touching arm.json, auto-mode.json or operator ADRs is a blueteam-fabric job; a pre-split agent-fabric job is refused at commit"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 37a653ab1f513bbd
---

## a job touching arm.json, auto-mode.json or operator ADRs is a blueteam-fabric job; a pre-split agent-fabric job is refused at commit

Since the operator split, projects/*/integration/gh/arm.json, policies/auto-mode.json and the
organisation's ADRs (ADR-059..073, docs/adr in blueteam-fabric) live in BlueTeam-OU/blueteam-fabric. A job
created before that with project agent-fabric (j1411, 2026-12-10) gets its commit refused by the
PreToolUse job fence (ADR-037 rule 3: one job's working copy), and `fabric-jobs project` is refused
once the job has a branch. Check the job's files' home before starting; if wrong, add the job
with `--project blueteam-fabric --working-copy ~/projects/blueteam-fabric`, close the old one,
switch. (j1411 → j1497, 2026-12-14.)

Operator ADR tooling: `adr.py --root <blueteam-fabric> index --write` and
`check --other <agent-fabric>`; `--root agent-fabric` writes only the engine half. A §5 rule may
not carry an amendment date ("a record reads current").

*Anchors: `blueteam-fabric:policies/auto-mode.json::Source control`, `tools/fabric/adr.py::--other`*

*Observed 2026-12-14 (fabric-coordinator)*
