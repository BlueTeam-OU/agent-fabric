---
role: "python-dev"
class: solution
topic: "j169-watch-restart-down-flag-merged"
description: "j169 #666 merged b782b506; watch gave up seconds after a carrier restart because `down` outlived recovery; test needs a long arm; review-report posting traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 73d2bf1601d3557d
---

## j169 #666 merged b782b506; watch gave up seconds after a carrier restart because `down` outlived recovery; test needs a long arm; review-report posting traps

#666 merged (1 work, 1 fix): `gzcoord-inbox --until-delivery` reset its `down`/`down_since` only when an arm returned, and an arm is up to an hour of answered slices, so after one carrier restart the next one was measured from the old outage and the watch exited 5 within seconds. `inbox.py` now stamps each answered slice (`fetch_noting`) and a failure after an answer starts a new outage (only under `until_delivery`; `--follow` output stays as before). Distribute REQUEST sent to the user (01a1f27e).

**Why:** arm length is nominal slice-seconds, so the flag outlives recovery.

**How to apply:**
- A test for this needs a fake carrier whose `wait` takes ~1 s and `--deadline 6900`; a fake that answers at once ends the arm (resetting `down`) and the bug does not reproduce.
- `control/upgrade.py` already restarts the client only when CARRIER_CODE changed; every fleet upgrade restarted because each touched `tools/fabric/gzcoord/`.
- Posting a reviewer's report: the classifier refuses an abridged copy written by the author; write it verbatim (the user approved this route), then `fabric-pr post-review N < file` bare, `fabric-review save N 1 < file` before `fabric-review next`.
- Request fields: `repository` is a local path, lists not scalars (`threat_model`), lens `concurrency` not `correctness`.

*Anchors: `tools/fabric/gzcoord/inbox.py::fetch_noting`, `tests/test_gzcoord_watch_carrier_restart.py`*

*Observed 2026-11-19 (python-dev)*
