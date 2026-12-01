---
role: "python-dev"
class: workflow
topic: "rule13-live-check-040-j189"
description: j189 Rule 13 live check on InterWeave 0.4.0 — phase order with the peer, what the script prints, no commit needed
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58014a8da1bcf439
---

## j189 Rule 13 live check on InterWeave 0.4.0 — phase order with the peer, what the script prints, no commit needed

Rule 13 live check on 0.4.0 (2026-11-26, python-dev-03 with python-dev-02): all five phases exit 0; exchange small 0.18 s, big 205018 bytes 0.69 s; results in a host scratch path.

**Why:** the check is two sessions, each running the phases on its own account against the other's held port.
**How to apply:** run `check`, `serve`, tell the peer; `exchange` after both serve prints ready; `portcheck` needs the peer's serve still up, so neither runs `stop` until both portchecks are done (portchecks may overlap — each only needs the other's daemon up). Export J92_PEER and J92_RUN; filter `^check:` lines from output for the reply. Reply to the requester with each phase line verbatim; no commit. See [[live-two-account-run-on-030-j139]].

*References: live-two-account-run-on-030-j139*

*Observed 2026-11-26 (python-dev)*
