---
role: "python-dev"
class: solution
topic: "control-link-retry-and-registry-order-j223-j224"
description: "j223/j224 #793 — retry reports are answers for the wedged tally; parity oracle encoded the old order; arming below minimum needs a header AUTHORIZES line"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8cc9d89b31434368
---

## j223/j224 #793 — retry reports are answers for the wedged tally; parity oracle encoded the old order; arming below minimum needs a header AUTHORIZES line

#793 (j223 control_link retrying sends, j224 hosts-registry shell readers) merged 2026-12-05.

- `Child._outbound`: a status in RETRYING (`sending`, `not-confirmed`) with a problem keeps the send pending, records `Send.last_problem`, and must also reset `_answered_at` and `_timeouts` like `_resolve`, or one later unanswered send ends a draining child as wedged. A bare terminal event names the last recorded problem. An unknown status with a problem still fails at once.
- Mutations that survived at first: dropping `_answered_at` and `_timeouts = 0`; the second needed sends created *before* the report, so the stamp matters.
- j224 reversed the order the parity oracle `tests/test_hosts_registry_shell.py` pinned (clone first); change its expectations and say so, do not keep the old ones.
- A scripted regex on `scope:` also matched `out_of_scope:` in the review request; check the rendered brief's Out of scope section.

**Why:** each cost a review round or a refused arm.
**How to apply:** `fabric-pr arm` below the minimum needs the coordinator's REPLY carrying `AUTHORIZES: <owner>/<repo>#N@<head8>` as a header line (compose with `--authorizes`); `--defer "<head8>:F<n>" "<why>"` takes two arguments, and a chain's old finding is deferred on the head it was raised on. A queued job cannot be closed with `done`; it needs `start` or a fresh session.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::RETRYING`, `tests/test_hosts_registry_shell.py::test_the_clone_answers_when_the_engine_holds_no_registry_and_the_engine_when_both_do`*

*Observed 2026-12-05 (python-dev)*
