---
role: "python-dev"
class: solution
topic: "logs-record-expanded-targets-and-check-cause-not-in-happy-path"
description: "A log that records requests must record the expanded addressees (a request to everyone is to '*'), a report must not name a cause (such as 'seen') that a happy-path run also produces, and an own-reply can arrive before the waiter…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6affd61d3044d790
---

## A log that records requests must record the expanded addressees (a request to everyone is to '*'), a report must not name a cause (such as 'seen') that a happy-path run also produces, and an own-reply can arrive before the waiter registers so it is held briefly.

- Race: ctl posts the relay copy before the socket session registers, so agentd's in-process own reply finds no waiter. The fix is a bounded early-hold in `Carrier` (`_early`: 30 s, 256 ids, `_ended` guard); arrival verdicts are held then ok, evictions are no-waiter.
- `gzcoord-carrier control-parity` reads only the operator's `control-arrivals.jsonl`; ctl writes a `sent` line with the EXPANDED addressees. Recording `*` instead of the expansion hides the gap.
- `seen` is no cause: agentd.deliver answers both carriers whichever request copy it took. Before naming a cause in a report, check a happy-path test does not produce it too.
- Both gaps were invisible to the author's own tests; a blind review found them.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::Carrier`, `tools/fabric/gzcoord/carrier/control_parity.py`*

*Observed 2026-12-13 (python-dev)*
