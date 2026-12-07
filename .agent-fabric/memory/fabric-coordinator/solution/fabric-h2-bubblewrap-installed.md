---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-bubblewrap-installed"
description: "review_check needs bubblewrap; fabric-h2 lacked it until 2026-12-05, so every blind review there \"ran nothing\" and traced by hand"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e07ecc782bc15025
---

## review_check needs bubblewrap; fabric-h2 lacked it until 2026-12-05, so every blind review there "ran nothing" and traced by hand

The review class's `review_check` tool (fabric-review MCP) runs commands in a bubblewrap sandbox. fabric-h2
(EL10) had no bubblewrap, so all four review rounds of #789 reported "nothing was run", every finding `likely`
and hand-traced. The owner installed it 2026-12-05 (`dnf install bubblewrap`, 0.10.0-5.el10_2); `bwrap
--unshare-all true` exits 0 from operator-fabric-h2.

**How to apply:** a review on a host whose report says "bubblewrap is not installed" is a host gap, not the
reviewer's: name it to the owner as a root install. New EL hosts need it in provisioning. Related:
[[fabric-h2-setup-lane]].

**Why provisioning missed it:** the host contract is `FABRIC_HOST_TOOLS`, mirrored in
`runtime/provisioning/platform/detect.sh` and `tools/fabric/provisioning/host_platform.py`; worker.py's missing-tool
check reads only that list, and bwrap was never on it (ci.yml installed it as an `extra`, saying "not a host tool").
j45 contracted the addition (`pkg_for bwrap -> bubblewrap`) to python-dev-02 as a commit on #784, REQUEST 01a2452c,
2026-12-05; the ci.yml comment, ADR-065 line and distribution stay with fabric-coordinator.

*References: fabric-h2-setup-lane*

*Anchors: `runtime/claude-code/review/README.md::review_check`*

*Observed 2026-12-05 (fabric-coordinator)*
