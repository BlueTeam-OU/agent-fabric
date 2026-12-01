---
role: "python-dev"
class: solution
topic: "leg-ready-before-requests-j163"
description: "j163 #709 — cold roster check ate the first send's budget; ready before taking requests; review traps (deleted test in a heredoc edit, arm --defer names the raising head, owner's word phrase)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dde368818595f9ce
---

## j163 #709 — cold roster check ate the first send's budget; ready before taking requests; review traps (deleted test in a heredoc edit, arm --defer names the raising head, owner's word phrase)

j163 (#709, merged 50e27625, 2026-11-26): after an agentd restart the InterWeave leg was not ready because the cold roster verification (gpg per row, `Directory._load` under a lock) consumed the first send's budget while agentd already took requests. Fix: `start_for_agentd(ready_wait_s=60, begin=False, on_started=EXIT_HOOKS.append)` warms the roster on a daemon thread joined for the budget, waits for the child, binds fabric-ctl's socket last, starts the inbox after `Running` exists. `Send.wait` clamps first (no negative figure). Relay request copies logged via `relay_arrival` in agentd; control-parity lists `request_carriers` per pair (None when the addressee's file was not given).

**Why:** traps that cost review rounds.
- A test whose assertion reads state only after return cannot pin an ordering; record the time/state inside the callback (stop-hook test).
- A python heredoc replace of a test block deleted the neighbouring test (round-3 P2); diff the test file's test count before committing.
- `accept()` tests the seen-set first, so a "seen" says nothing about `to`/`from`; a set test on a non-str `from` raises TypeError and the relay loop reads it as "relay unreachable".
- `fabric-pr arm --defer` names the head the finding was raised on (`26db7709:F4`), not the current head; a security-boundary PR under 8 work commits needs "the owner's word" in `--basis`.
- `fabric-review next` refused ("head has not moved") after a saved round; a hand-edited request JSON with range and `review_round` worked.

**How to apply:** for a start-up readiness change, test the default arguments hold nothing back and that the stop hook is given before the wait; run mutation per behaviour after the commit.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::start_for_agentd`, `tools/fabric/control/agentd.py::relay_arrival`, `tools/fabric/gzcoord/carrier/control_parity.py::request_arrivals`*

*Observed 2026-11-26 (python-dev)*
