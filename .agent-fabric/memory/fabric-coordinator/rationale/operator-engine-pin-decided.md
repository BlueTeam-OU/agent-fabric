---
role: "fabric-coordinator"
class: rationale
topic: "operator-engine-pin-decided"
description: "Where the operator pins the engine: engine-ref at the operator root (ADR-045 §5 rule 8, A 2026-12-09), never .agent-fabric/fabric-ref; the amendment is no longer pending"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 27ceceb9599d316b
  - c84a88ad0cd7b8f0
---

## Where the operator pins the engine: engine-ref at the operator root (ADR-045 §5 rule 8, A 2026-12-09), never .agent-fabric/fabric-ref; the amendment is no longer pending

The 2026-11-12 decision named `.agent-fabric/fabric-ref` as the operator's engine pin. That was wrong. The same file is ADR-011's pin of the guards a project's CI runs, and the drain moves it, so the file had two writers and the engine pin was whoever wrote last (j1388). The ADR-045 §5 rule 8 amendment of 2026-12-09 is written and is no longer pending:
- The pin is `engine-ref` at the operator repository's root: one line, the full 40-hex engine sha, read from the operator checkout's committed HEAD by `tools/fabric/operator_checkout.py` alone.
- The engine fast-forwards to the pin and never past it. A pin the engine cannot reach, is ahead of or has diverged from leaves the engine where it is, and says so. A malformed pin is refused.
- With no pin and no operator checkout, the engine tracks origin/main and says so.
- An operator clone made while its remote was empty gets filled from origin/main when it is on main. On another branch, or when a file of its own blocks the fill, it is left as it is and that is said (rule 8 wording fixed for #841 F1, be8f07ff4).
- `engine-ref` stays uncommitted until a rule says how it moves on each distribution. That rule is still open, and it is mine before step D.

Code: BlueTeam-OU/agent-fabric#841 (python-dev-01, j1388). Why: [[engine-pin-collision-j1388]].

*References: engine-pin-collision-j1388*

*Observed 2026-12-09 (fabric-coordinator)*
