---
role: "python-dev"
class: solution
topic: "ctl-close-after-dual-grace-explains-epipe-in-agentd-j148"
description: "agentd \"not reading (Broken pipe)\" lines are late carrier copies hitting a socket fabric-ctl closed after DUAL_GRACE_S; reworded by j144"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2d301c9b1e56c8fb
---

## agentd "not reading (Broken pipe)" lines are late carrier copies hitting a socket fabric-ctl closed after DUAL_GRACE_S; reworded by j144

j148: agentd's "fabric-ctl's connection ... is not reading (Broken pipe): dropped" (134 since 2026-11-13) is fabric-ctl closing its socket after every account answered plus `DUAL_GRACE_S` (3 s, ctl.py); agentd's session loop sees a close only at its next select (<=0.5 s), so a copy landing in the gap gets EPIPE. `f5ea443f` (j144) already words a closed peer "session had ended" and keeps "not reading" for a write timeout. Diagnosed from code only: the operator's journal and control-arrivals.jsonl are another account's and a probe of them is refused.

**Why:** the requester asked for rows lost; I could only say none by the code.
**How to apply:** for a log-count question on another account's files, answer from the code, state what is unread, and give the owner the count to run; do not probe their home.

*Anchors: `tools/fabric/control/ctl.py::DUAL_GRACE_S`, `tools/fabric/gzcoord/carrier/control_link.py::had ended`*

*Observed 2026-11-19 (python-dev)*
