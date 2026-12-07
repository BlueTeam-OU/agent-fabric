---
role: "fabric-coordinator"
class: solution
topic: "no-answer-row-late-vs-dropped"
description: "a fabric-ctl \"no answer\" row: tell a late reply from a dropped send in control-arrivals.jsonl"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c644527b07932430
---

## a fabric-ctl "no answer" row: tell a late reply from a dropped send in control-arrivals.jsonl

A `fabric-ctl` row reading `no answer` is either a dropped send or a reply after the op's deadline (ping: 5 s,
the ctl.py op timeout table; hold: default 20 s). Tell them apart in the operator's
`~/.local/state/agent-fabric/agents/<login>/control-arrivals.jsonl`: a reply whose `in_reply_to` is the run's
request with verdict `no-waiter` arrived late; a drop prints `not sent to <addr> (...)` on stderr. The sends are
resolved by the operator's own agentd, so check its start time is after the clone's fast-forward before
calling a read-back live. Read back 2026-12-05 for #793 (j47): 3 rows during an upgrade were all late
(3-7 s past 5 s), none dropped; operator/docs/live-checks/2026-12-05-control-link-keeps-a-retried-send.md.
`docs/live-checks` is a symlink: `git add` the `operator/docs/live-checks/` path.

*Anchors: `tools/fabric/control/ctl.py::not sent to`, `tools/fabric/gzcoord/carrier/control_link.py::control-arrivals.jsonl`*

*Observed 2026-12-05 (fabric-coordinator)*
