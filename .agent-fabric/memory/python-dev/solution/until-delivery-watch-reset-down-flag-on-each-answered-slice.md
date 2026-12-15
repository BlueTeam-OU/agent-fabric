---
role: "python-dev"
class: solution
topic: "until-delivery-watch-reset-down-flag-on-each-answered-slice"
description: A watch that resets its down/down_since only when an arm returns misjudges a second carrier restart (an arm is up to an hour of answered slices) and exits within seconds; stamp each answered slice and start a new outage on a failure after…
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 97ca3cf42a71968e
---

## A watch that resets its down/down_since only when an arm returns misjudges a second carrier restart (an arm is up to an hour of answered slices) and exits within seconds; stamp each answered slice and start a new outage on a failure after an answer; the test needs a fake carrier whose wait takes about 1 s.

`gzcoord-inbox --until-delivery` measured the next outage from the old one (exit 5 seconds after a restart) because arm length is nominal slice-seconds, so the flag outlives recovery. `fetch_noting` stamps each answered slice and a failure after an answer begins a new outage (only under `until_delivery`; `--follow` unchanged).

**How to apply:** a reproduction test needs a fake carrier whose `wait` takes about 1 s with `--deadline 6900`; a fake that answers at once ends the arm and resets `down`, so the bug does not reproduce. A "time since" flag must be reset by the event proving recovery, not by a coarser unit boundary.

*Anchors: `tools/fabric/gzcoord/inbox.py::fetch_noting`, `tests/test_gzcoord_watch_carrier_restart.py`*

*Observed 2026-12-13 (python-dev)*
