---
role: "python-dev"
class: workflow
topic: "arm-below-min-security-boundary-j229"
description: "How to arm a security-boundary PR below the work-commit minimum: the coordinator's header AUTHORIZES, then --authorization with --basis"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c6f3bcacaf7fcf5b
---

## How to arm a security-boundary PR below the work-commit minimum: the coordinator's header AUTHORIZES, then --authorization with --basis

#804 (session_proc, 2 work, 1 fix) armed and merged. `fabric-pr arm --dry-run` names the refusal; ask the running coordinator (`fabric-ctl all presence`, address `fabric-h2/operator-fabric-h2`, not develop-qzapp/) by REQUEST. Its DECISION carries AUTHORIZES in the header; then `fabric-pr arm N --authorization <id> --basis "<line>"` (--basis is required even with --authorization). Post-review and arm must be bare commands (no cd, pipe, 2>&1). The authorization may carry a condition (here: read back a 2.1.332 bg session's comm/argv[0], job j230); `fabric-jobs deliver` refuses a merged PR, use `done`.
**Why:** each of these cost a refused call. **How to apply:** follow this order next time.

*Anchors: `tools/fabric/github/arm.py::--authorization`*

*Observed 2026-12-06 (python-dev)*
