---
role: "fabric-coordinator"
class: workflow
topic: "code-high-dispatch-no-ask"
description: "owner 2026-11-27: dispatching code-high needs no per-dispatch authorisation; the guard no longer asks (code-plan still does)"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6961442e92cc8d4a
---

## owner 2026-11-27: dispatching code-high needs no per-dispatch authorisation; the guard no longer asks (code-plan still does)

The owner, 2026-11-27, in the coordinator's session: "you ask me authorization in dispatching code-high agents. no longer necessary, update".

Landed as acaea1475 on the j1088 branch, recorded as job j1125: `tools/fabric/guards/dispatch_guard.py` asks only for code-plan now. ADR-005 rule 2 is amended (A 2026-11-27). CLAUDE.md, the subagent-dispatch skill and code-plan.md were changed with it.

**Why:** since delegation became the default (ADR-005 A 2026-11-12), the owner approved every code-high dispatch, so the prompt cost time and decided nothing.
**How to apply:** dispatch code-high for difficult or high-consequence work without asking the owner first. The guard still checks the model alias `opus`, worktree isolation and the routed effort. code-plan keeps its ask, because the owner's word named code-high alone. The guard runs from the managed snapshot, so until the owner installs main's managed settings the harness still asks. Related: [[delegate-to-subagents]], [[routing-change-needs-managed-reinstall]].

*References: delegate-to-subagents, routing-change-needs-managed-reinstall*

*Anchors: `tools/fabric/guards/dispatch_guard.py::if kind == "code-plan":`*

*Observed 2026-11-27 (fabric-coordinator)*
