---
role: "fabric-coordinator"
class: workflow
topic: "arm-boundary-basis-owner-word"
description: "arming a security-boundary PR under boundary_min on the owner's word — the basis must carry the literal phrase \"the owner's word\""
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "settings-blueteam"
    working_copy: "agent-fabric-settings"
derived_from:
  - f49a0c4bca5e70ef
---

## arming a security-boundary PR under boundary_min on the owner's word — the basis must carry the literal phrase "the owner's word"

`fabric-pr arm <n>` on a security-boundary change below `boundary_min` (8) is
refused until `--basis` contains the literal phrase "the owner's word", even
when the owner said "arm <n>" in the session. Seen on
BlueTeam-OU/agent-fabric-settings#15 (2026-12-05, j1273): every `repos/*.json`
in the settings repository is a boundary path, so a one-work-commit settings
PR always needs it. Working form:
`fabric-pr arm 15 --basis "the owner's word <date> ('arm 15'): …"`.
Also: `fabric-review next` refuses a request whose range base is `origin/main`;
pin `range:` to the round-1 base sha and set `card_base` before round 2.

*Anchors: `agent-fabric:tools/fabric/github/arm.py::the owner's word`, `agent-fabric:tools/fabric/github/arm_policy.py::boundary_min`*

*Observed 2026-12-05 (fabric-coordinator)*
