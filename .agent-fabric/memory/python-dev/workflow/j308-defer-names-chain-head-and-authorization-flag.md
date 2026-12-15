---
role: "python-dev"
class: workflow
topic: "j308-defer-names-chain-head-and-authorization-flag"
description: "arm --defer wants the head8 a finding was RAISED on (open list in the refusal), and a boundary PR under 8 needs --authorization <AUTHORIZES message id> plus \"fabric-coordinator's word\" in --basis"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6017fd75e95050c2
---

## arm --defer wants the head8 a finding was RAISED on (open list in the refusal), and a boundary PR under 8 needs --authorization <AUTHORIZES message id> plus "fabric-coordinator's word" in --basis

#826 (j308) merged. A round-1 P3 stayed open in its chain after later heads; `--defer "<raised-on head8>:F<n>" "<why>"` (not the current head). Boundary PR with 2 work commits: `--authorization <id of the coordinator's AUTHORIZES REPLY>` and a `--basis` carrying "fabric-coordinator's word". The original review request is not stored: a re-review after a merge-of-main is a fresh `mode: review` request over origin/main..head; a verdict-shaped compatibility sentence ("unchanged") refuses the render.

*Observed 2026-12-08 (python-dev)*
