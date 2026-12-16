---
role: "fabric-coordinator"
class: solution
topic: "stranded-column-readback"
description: "how to read the 'stranded' column of fabric-ctl all interweave, and what j897 measured on 2026-12-07"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6d15608918335927
---

## how to read the 'stranded' column of fabric-ctl all interweave, and what j897 measured on 2026-12-07

`fabric-ctl all interweave` has a `stranded` column (commit 1ab05b35f, via #617):
deliveries in an account's carrier outbox older than STRANDED_AFTER_S = 600 s
(tools/fabric/gzcoord/carrier/position.py). `-` = the agent doesn't report its
outbox, `?` = couldn't read it, an integer = live count; `0` is gate 2's soak answer.
j897, 2026-12-07 on b5d777f66: 32/32 ok, carrier-only, 0.4.0, stranded 0.
Told python-dev-03 in REPLY 01a25124-c21a-7f25-8e63-25e08d2dd755.
Note: "1ab05b35" in a job title was a commit, not a message id; find
message ids in ~/.local/state/agent-fabric/agents/<login>/gzcoord-sent.jsonl.
Related: [[upgrade-iw-leg-readback-arrivals]], [[gate-2-drills-2026-11-26]].

*References: gate-2-drills-2026-11-26, upgrade-iw-leg-readback-arrivals*

*Anchors: `tools/fabric/gzcoord/carrier/position.py::STRANDED_AFTER_S`, `tools/fabric/control/ctl.py::_stranded_cell`*

*Observed 2026-12-07 (fabric-coordinator)*
