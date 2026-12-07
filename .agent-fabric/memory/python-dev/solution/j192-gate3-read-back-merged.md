---
role: "python-dev"
class: solution
topic: "j192-gate3-read-back-merged"
description: "j192 gate 3 live read-back merged (#759); lint, authorization, env-override and socket-window traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 551f6f2eff088e39
---

## j192 gate 3 live read-back merged (#759); lint, authorization, env-override and socket-window traps

#759 merged 2026-12-02 (head 826804880): tests/live_gate3.py + tests/live_gate3_hostexec_read.py, operator-run, not collected.
- Bash with a loop/case is refused by the corpus lint (ADR-040 §5, allowlist only shrinks): write live-check scripts in Python.
- docs/live-checks is outside my entry: the record goes to the coordinator as text; a hook refuses the commit silently.
- Under 8 work commits, arming needs the coordinator's header-form AUTHORIZES per head; a new commit needs a new word. `fabric-pr arm` also wants `--basis`.
- Per-step timeouts: derive from `ctl.parse_args(...)["timeout"]` plus a margin; the carrier-only write reads the whole fleet first (T*(placements+2)).
- Operator agentd runs `dual`: the carrier read is refused and fabric-ctl falls back to hostexec; `FABRIC_CONTROL_CARRIER=interweave` in a command's own env (a unit drop-in does not reach a shell).
- control.sock refuses ~15 s after an agentd start: j202 is the fix.
**Why:** saves the next live read-back from the same reds. **How to apply:** see the bullets before building a live-check script.

*Anchors: `tests/live_gate3.py::fleet_budget`*

*Observed 2026-12-02 (python-dev)*
