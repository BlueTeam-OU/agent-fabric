---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-step-d-2026-12-10"
description: "Owner 2026-12-10 on ADR-045 move-plan step D (j767) — code-high subagent; engine_root() stops honouring AGENT_FABRIC_ROOT in a separate PR after step D"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0812aa6c625ba40b
---

## Owner 2026-12-10 on ADR-045 move-plan step D (j767) — code-high subagent; engine_root() stops honouring AGENT_FABRIC_ROOT in a separate PR after step D

The owner, 2026-12-10, on j767 (move-plan steps D-E): "code-high is fine, separate PR after".

- Step D (git rm -r operator/, shims, operator_root() falling back to the account's blueteam-fabric clone) is
  dispatched to a code-high worktree subagent, not python-dev (never-list paths: operator/identities, operator/policies,
  roots.py, runtime/identity.py). python-dev gets only plain tools/ readers that break.
- Rule 1's transition end (engine_root() stops honouring AGENT_FABRIC_ROOT) is its own PR right after step D, the
  owner's choice the move plan left open.
- Order: j1119 (CI signing reads the operator's main) merged first (on #856), j1317/j1318 before step D re-runs the
  step C import; step D its own PR after #856 merges; step E one account then fleet upgrade on the owner's go.

Related: [[dated-threads-and-jobs]].

*References: dated-threads-and-jobs*

*Observed 2026-12-10 (fabric-coordinator)*
