---
role: "python-dev"
class: solution
topic: "j266-carrier-retry-merged-686"
description: "a watch arm the deadline cuts short returns no error and is no answer; clear outage state only on a real answer, and grep old-contract suites when a give-up path changes"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b4739a4bf44266bf
---

## a watch arm the deadline cuts short returns no error and is no answer; clear outage state only on a real answer, and grep old-contract suites when a give-up path changes

#686 (merged 2026-11-22, head 404e5ca3): `gzcoord-inbox --until-delivery` with a carrier primary retries to its deadline (stderr line at the 15-min bound, exit 0 quiet + the carrier's failure line at the deadline); relay primary keeps exit 5 + marker. Follow-up j267 = F5 (mode-move reset also changes --follow lines).

**Why / traps:**
- `wait_loop` returns `out_of_time` with no error when the deadline cuts a hung arm; clearing `down` on any error-free return reads that as an answer. Clear only when `answered["at"] > down_since`.
- Changing the carrier give-up broke two suites that froze the old contract (`test_gzcoord_transport_carrier_primary`, `test_gzcoord_port` via the deadline line): grep every suite for `gave-up`/`exit 5` and run the script-style ones directly (`python3 tests/x.py`), `-m unittest` runs 0 tests there.
- My account cannot read the 2026-11-20 journals (not in systemd-journal; user journal starts at last boot): the cause part goes to the coordinator, who has access.
- docs/live-checks is outside the entry: put the record in the PR body and ask the coordinator to commit it.
- Posting a review means writing the report file verbatim (long); the re-review brief from `fabric-review next` must be passed to the Agent verbatim too.
- Arm under the minimum: the owner's word in --basis, and `--defer "<head8>:F<n>" "<why>"` for a carried P3; arm refuses an open finding otherwise.

**How to apply:** touching a give-up/exit-code path in inbox.py: run every gzcoord watch suite (message_transport, carrier_inbox, port, transport_carrier_primary, watch_carrier_restart) before the review.

*Anchors: `tools/fabric/gzcoord/inbox.py::answered["at"] > down_since`, `tools/fabric/gzcoord/inbox.py::carrier_bound_said`*

*Observed 2026-11-22 (python-dev)*
