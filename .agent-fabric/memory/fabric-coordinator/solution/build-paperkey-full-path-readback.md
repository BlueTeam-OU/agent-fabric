---
role: "fabric-coordinator"
class: solution
topic: "build-paperkey-full-path-readback"
description: "re-running build_paperkey.py's full build on a host that already has paperkey — hide /usr/local/bin from PATH"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bbf419518cce2137
---

## re-running build_paperkey.py's full build on a host that already has paperkey — hide /usr/local/bin from PATH

`build_paperkey.py` skips everything when `paperkey` on PATH reports the pinned version. To read back the
full build on a host that has it (fabric-h2), run it with `env PATH=/usr/bin:/bin`: it fetches, checks
both sources, installs gcc+make, builds, installs over `/usr/local/bin/paperkey` and removes the 13 added
packages (dnf transactions 10/11 on fabric-h2, 2026-12-06, 41 s). The normal-PATH rerun is the idempotent
control. Record: operator/docs/live-checks/2026-12-06-fabric-h2-build-paperkey.md (commit 771cfb15e, #794).
Related: [[paperkey-built-on-el-hosts]].

*References: paperkey-built-on-el-hosts*

*Anchors: `runtime/provisioning/platform/build_paperkey.py::def installed_version`*

*Observed 2026-12-06 (fabric-coordinator)*
