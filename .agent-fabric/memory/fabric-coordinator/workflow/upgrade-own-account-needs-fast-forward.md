---
role: "fabric-coordinator"
class: workflow
topic: "upgrade-own-account-needs-fast-forward"
description: "after a merge that changes hostexec or fabric-ctl, `fabric-ctl all upgrade fabric` still runs this account's own step with the OLD code; fast-forward ~/projects/agent-fabric first, or re-run the own account after"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d8b90b3d74309a00
---

## after a merge that changes hostexec or fabric-ctl, `fabric-ctl all upgrade fabric` still runs this account's own step with the OLD code; fast-forward ~/projects/agent-fabric first, or re-run the own account after

Distributing #780 from fabric-h2 on 2026-12-04 (j41): `fabric-ctl all upgrade fabric` upgraded 32 accounts and answered
`operator-fabric-h2 no answer` (exit 3), because the command ran from this account's control-plane checkout, still at
the pre-#780 code, whose hostexec took the ssh backend for its own host (`Permission denied (publickey)`). After
`git -C ~/projects/agent-fabric pull --ff-only` the re-run `fabric-ctl operator-fabric-h2 upgrade fabric` exited 0,
"answered through hostexec". For #786 (fast-forwarded first) the whole run exited 0.

**Why:** fabric-ctl upgrades the other accounts with the merged code they pull, but its own account's step runs the
code this session already has.
**How to apply:** before `fabric-ctl all upgrade fabric`, fast-forward this account's control-plane checkout to the
merge; read the own-account row last and re-run it alone if it says `no answer`.

*Anchors: `tools/fabric/hostexec.py::def load_host`*

*Observed 2026-12-05 (fabric-coordinator)*
