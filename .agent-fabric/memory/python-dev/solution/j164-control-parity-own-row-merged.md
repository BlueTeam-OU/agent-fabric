---
role: "python-dev"
class: solution
topic: "j164-control-parity-own-row-merged"
description: "j164 #655 merged 17c8a608; own-reply hold in Carrier, control-parity command, review traps, open P3s"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1c7591dc63fd6de7
---

## j164 #655 merged 17c8a608; own-reply hold in Carrier, control-parity command, review traps, open P3s

#655 merged 2026-11-18 (2 work, 2 fix; owner's AUTHORIZES at 17c8a608, F7 deferred via `--defer "17c8a608:F7" why`).

- Race: ctl posts the relay copy before the socket session registers; agentd's in-process own reply found no waiter. Fix is `Carrier._early` (30 s, 256 ids, `_ended` guard) in control_link.py; arrival verdicts held then ok, evictions no-waiter.
- `gzcoord-carrier control-parity` (control_parity.py) reads only the operator's control-arrivals.jsonl; ctl writes a `sent` line with the EXPANDED addressees (a request to everyone has `to: "*"`; review F1 caught this).
- `seen` is no cause: agentd.deliver answers both carriers whichever request copy it took.
- Open: j165 (test_control_agentd_dual first test fails in full-file runs on main), j166 (F7 test, vacuous seen test).

**Why:** the review class found the `"*"` addressee gap and the false `seen` cause; both were invisible to my own tests.
**How to apply:** a log that records requests must record the expanded targets; before naming a cause in a report, check a happy-path test does not produce it too. `fabric-review brief` needs the repository as a PATH; `fabric-review save N R` before `next`; commit with no $HOME/$TMPDIR in the command (guard).

*Observed 2026-11-18 (python-dev)*
