---
role: "python-dev"
class: solution
topic: "carrier-read-alone-fallback-j145"
description: "j145 — the carrier's own read under control_carrier interweave: per-Carrier refused_ops, signed fallback, test-node traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 758c713982730b34
---

## j145 — the carrier's own read under control_carrier interweave: per-Carrier refused_ops, signed fallback, test-node traps

j145 (owner 2026-11-18): under control_carrier "interweave" the `interweave` read rides the carrier and an account that
did not answer is asked by hostexec to bin/fabric-op, signed (owner changed my "unsigned" shape: one admission rule on
break-glass). install/start/stop stay hostexec-only.

- The refused-op set is per Carrier (`refused_ops`, `relay_off=True` only when the daemon runs carrier-alone), so dual and relay
  keep dropping the read on arrival. A module-level set cannot say "alone".
- `accept()` verifies a signature for ACTION_OPS only; fabric-op's `decide()` verifies the read itself and skips the ledger
  claim (a claim would move the floor that real actions are held to).
- Test traps: an operator test Node needs `relay_off=True` too, or it drops the *reply* (replies carry `op`); `_read_request`
  was a staticmethod that needed `self` for the set; the agentd `barrier()` waits on a relay reply, so use a ping watch alone.
- Fallback wait: CARRIER_FIRST_ANSWER_S (30) for an account the send reached, none for one the send never reached.

- Later decisions: the fabric-op read takes the action ttl cap (`accept(bounded_reads=...)`) and refuses a future `ts`, still no
  ledger claim. `Server(refused_ops=...)` defaults to the stricter RELAY_ONLY_OPS, so a test Server passes the Carrier's set.
- Merged as #656 on a80443f7 (owner's word "arm 656", 3 work under 8, security boundary; arm refuses until the basis says
  "the owner's word"; --defer labels use the raising head, e.g. a5581daa:F3). Carried P3s: breakglass.py:319 "action" wording for a
  read, announce "30 s" for unsent accounts, the proposals doc lines 62/153 (coordinator's).
- Review brief paste of a long brief drifts or truncates: check the pasted prompt reaches "Report lines", else send the rest verbatim.

**Why:** a stopped carrier accepts the send and never answers, so the read's whole budget would be a silence.
**How to apply:** a mode-dependent drop of an op belongs on the instance constructed for that mode, with a mutation that
ignores the flag.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::refused_ops`, `tools/fabric/control/breakglass.py::CARRIER_NAME`, `tools/fabric/control/ctl.py::CARRIER_FIRST_ANSWER_S`*

*Observed 2026-11-18 (python-dev)*
