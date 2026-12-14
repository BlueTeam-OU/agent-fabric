---
role: "python-dev"
class: solution
topic: "blocker-and-settle-readers-share-one-answer-predicate"
description: "blockers.check_request must read inbound answers as settle.py reads outbound ones: any type with a non-empty IN-REPLY-TO, not only REPLY; the sender is not compared with the request's addressee, a known unproven risk."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 68f8b3765e6fcf1f
---

## blockers.check_request must read inbound answers as settle.py reads outbound ones: any type with a non-empty IN-REPLY-TO, not only REPLY; the sender is not compared with the request's addressee, a known unproven risk.

`check_request` clears an `--on-request` blocker on any inbound message (no `type='REPLY'` filter) that has a non-empty IN-REPLY-TO. The owed window and the unreadable-receipt-time rule (owed only for a row that asks this login for a reply) live in the jobs.py docstring. If a blocker ever clears on a third party's message, that is the unproven sender-vs-addressee gap: raise it. ADR text still saying "REPLY" is the coordinator's to change.

**Arming in agent-fabric:** the minimum is 1 work commit. `fabric-pr arm N --dry-run --basis "..."` (basis required even for a dry run); arm yourself once CI incl. platform-smoke is green.

**Review brief recipe:** `fabric-review brief req.yaml` with mode, repository, range, pr, objective, requirements; post with `fabric-pr post-review N --model fable` and the fenced dispatch header. See [[an-answer-needs-accepted-state-and-nonblank-in-reply-to]].

*References: an-answer-needs-accepted-state-and-nonblank-in-reply-to*

*Anchors: `tools/fabric/jobsparts/blockers.py::check_request`*

*Observed 2026-12-13 (python-dev)*
