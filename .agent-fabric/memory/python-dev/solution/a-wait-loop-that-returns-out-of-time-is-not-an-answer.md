---
role: "python-dev"
class: solution
topic: "a-wait-loop-that-returns-out-of-time-is-not-an-answer"
description: "A retrying watch must clear its 'down' state only on an answer newer than the outage; a changed give-up breaks suites that froze the old contract, found by grepping them all"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b433c958c9fbed27
---

## A retrying watch must clear its 'down' state only on an answer newer than the outage; a changed give-up breaks suites that froze the old contract, found by grepping them all

A watch with a carrier primary retries to its deadline (stderr line at the 15-min bound, exit 0 quiet + the carrier's failure line at the deadline); a relay primary keeps exit 5 + marker.
- `wait_loop` returns `out_of_time` with no error when the deadline cuts a hung arm; clearing `down` on any error-free return reads that as an answer. Clear only when `answered["at"] > down_since`.
- Changing the give-up broke two suites that froze the old contract: grep every suite for `gave-up`/`exit 5`, and run script-style suites directly (`python3 tests/x.py`; `-m unittest` runs 0 tests there). Before the review, run every watch suite.
- My account cannot read the journals of an earlier date (not in systemd-journal): the cause part goes to the coordinator, who has access. docs/live-checks is outside the entry: put the record in the PR body and ask the coordinator to commit it.
- Arm under the minimum: the owner's word in `--basis`, `--defer` for a carried P3.

*Anchors: `tools/fabric/gzcoord/inbox.py::answered["at"] > down_since`, `tools/fabric/gzcoord/inbox.py::carrier_bound_said`*

*Observed 2026-12-13 (python-dev)*
